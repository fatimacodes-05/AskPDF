import os
import uuid
import re
from flask import render_template, request, redirect, url_for, flash, jsonify, send_file
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from flask import Response, stream_with_context
from models import db, User, Document, ChatSession, ChatMessage
from app.rag_engine import RAGEngine
from app.speech_service import SpeechToTextService
from app.tts_service import TextToSpeechService
import tempfile

rag_engine = RAGEngine()
speech_service = SpeechToTextService(model_name="base")  # Use base model for good balance
tts_service = TextToSpeechService(language='en', slow=False)  # Initialize TTS service

def register_routes(app):
    def allowed_file(filename):
        return '.' in filename and filename.rsplit('.', 1)[1].lower() == 'pdf'
    
    def allowed_audio_file(filename):
        """Check if uploaded file is an allowed audio format"""
        audio_extensions = speech_service.get_supported_formats()
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in audio_extensions

    @app.route('/')
    def index():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        return redirect(url_for('login'))

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if request.method == 'POST':
            username = request.form['username']
            email = request.form['email']
            password = request.form['password']

            if User.query.filter_by(username=username).first():
                flash('Username already exists')
                return render_template('register.html')

            if User.query.filter_by(email=email).first():
                flash('Email already registered')
                return render_template('register.html')

            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash('Registration successful')
            return redirect(url_for('login'))

        return render_template('register.html')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            username = request.form['username']
            password = request.form['password']
            user = User.query.filter_by(username=username).first()
            if user and user.check_password(password):
                login_user(user)
                return redirect(url_for('dashboard'))
            flash('Invalid username or password')
        return render_template('login.html')

    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        return redirect(url_for('login'))

    @app.route('/dashboard')
    @login_required
    def dashboard():
        documents = Document.query.filter_by(user_id=current_user.id).order_by(Document.upload_date.desc()).all()
        return render_template('dashboard.html', documents=documents)

    @app.route('/upload', methods=['POST'])
    @login_required
    def upload_file():
        if 'file' not in request.files or request.files['file'].filename == '':
            flash('No file selected')
            return redirect(url_for('dashboard'))

        file = request.files['file']
        if file and allowed_file(file.filename):
            filename = str(uuid.uuid4()) + '.pdf'
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)

            document = Document(
                filename=filename,
                original_filename=secure_filename(file.filename),
                file_path=filepath,
                file_size=os.path.getsize(filepath),
                user_id=current_user.id
            )

            db.session.add(document)
            db.session.commit()

            if rag_engine.process_document(filepath, document.id):
                document.processed = True
                db.session.commit()
                rag_engine.save_summary_to_file(document.id)
                rag_engine.save_flashcards_to_file(document.id)
                flash('Document uploaded and processed successfully!')
            else:
                flash('Document uploaded but processing failed')

            return redirect(url_for('dashboard'))
        else:
            flash('Only PDF files are allowed')
            return redirect(url_for('dashboard'))

    @app.route('/chat/<int:doc_id>')
    @login_required
    def chat(doc_id):
        document = Document.query.get_or_404(doc_id)
        if document.user_id != current_user.id:
            flash('Access denied')
            return redirect(url_for('dashboard'))

        chat_session = ChatSession.query.filter_by(user_id=current_user.id, document_id=doc_id, session_type='qa').first()
        if not chat_session:
            chat_session = ChatSession(
                session_name=f"Chat with {document.original_filename}",
                user_id=current_user.id,
                document_id=doc_id,
                session_type='qa'
            )
            db.session.add(chat_session)
            db.session.commit()

        messages = ChatMessage.query.filter_by(session_id=chat_session.id).order_by(ChatMessage.timestamp.asc()).all()
        
        # Pass TTS availability to template
        return render_template('chat.html', 
                             document=document, 
                             messages=messages, 
                             session_id=chat_session.id,
                             tts_available=True)  # Add this line

    @app.route('/transcribe_audio', methods=['POST'])
    @login_required
    def transcribe_audio():
        """Transcribe uploaded audio file to text using Whisper"""
        try:
            if 'audio' not in request.files:
                return jsonify({'error': 'No audio file provided'}), 400
            
            audio_file = request.files['audio']
            
            if audio_file.filename == '':
                return jsonify({'error': 'No file selected'}), 400
            
            # Check if file format is supported
            if not allowed_audio_file(audio_file.filename):
                supported_formats = ', '.join(speech_service.get_supported_formats())
                return jsonify({
                    'error': f'Unsupported audio format. Supported formats: {supported_formats}'
                }), 400
            
            # Read audio file bytes
            audio_bytes = audio_file.read()
            
            # Get file extension
            file_extension = audio_file.filename.rsplit('.', 1)[1].lower()
            
            # Transcribe audio
            transcribed_text = speech_service.transcribe_from_bytes(audio_bytes, file_extension)
            
            if transcribed_text is None:
                return jsonify({'error': 'Failed to transcribe audio'}), 500
            
            if not transcribed_text.strip():
                return jsonify({'error': 'No speech detected in audio'}), 400
            
            return jsonify({
                'text': transcribed_text,
                'success': True
            })
            
        except Exception as e:
            app.logger.error(f"Error in transcribe_audio: {e}")
            return jsonify({'error': f'Server error: {str(e)}'}), 500

    @app.route('/generate_speech', methods=['POST'])
    @login_required
    def generate_speech():
        """Convert text to speech using gTTS and return audio file"""
        try:
            data = request.get_json()
            text = data.get('text', '').strip()
            
            if not text:
                return jsonify({'error': 'No text provided'}), 400
            
            # Check text length (gTTS has limits)
            if len(text) > 5000:
                return jsonify({'error': 'Text too long (max 5000 characters)'}), 400
            
            # Generate audio file
            audio_bytes = tts_service.text_to_speech_bytes(text)
            
            if audio_bytes is None:
                return jsonify({'error': 'Failed to generate speech'}), 500
            
            # Create temporary file to serve
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
            temp_file.write(audio_bytes)
            temp_file.close()
            
            def remove_temp_file(response):
                try:
                    os.unlink(temp_file.name)
                except OSError:
                    pass
                return response
            
            # Return audio file
            return send_file(
                temp_file.name,
                mimetype='audio/mpeg',
                as_attachment=True,
                download_name=f'speech_{uuid.uuid4().hex[:8]}.mp3'
            )
            
        except Exception as e:
            app.logger.error(f"Error in generate_speech: {e}")
            return jsonify({'error': f'Server error: {str(e)}'}), 500

    @app.route('/generate_audio', methods=['POST'])
    @login_required
    def generate_audio():
        """Generate audio for TTS - this endpoint was missing!"""
        try:
            data = request.get_json()
            text = data.get('text', '').strip()
            
            if not text:
                return jsonify({'error': 'No text provided'}), 400
            
            # Check text length (gTTS has limits)
            if len(text) > 5000:
                return jsonify({'error': 'Text too long (max 5000 characters)'}), 400
            
            # Generate audio bytes
            audio_bytes = tts_service.text_to_speech_bytes(text)
            
            if audio_bytes is None:
                return jsonify({'error': 'Failed to generate speech'}), 500
            
            # Return audio as blob
            return Response(
                audio_bytes,
                mimetype='audio/mpeg',
                headers={
                    'Content-Disposition': 'attachment; filename=speech.mp3',
                    'Content-Length': str(len(audio_bytes))
                }
            )
            
        except Exception as e:
            app.logger.error(f"Error in generate_audio: {e}")
            return jsonify({'error': f'Server error: {str(e)}'}), 500

    @app.route('/tts_settings', methods=['GET', 'POST'])
    @login_required
    def tts_settings():
        """Get or update TTS settings"""
        if request.method == 'POST':
            data = request.get_json()
            
            # Update language
            language = data.get('language')
            if language and tts_service.set_language(language):
                pass  # Language set successfully
            
            # Update speed
            slow = data.get('slow', False)
            tts_service.set_speed(slow)
            
            return jsonify({
                'success': True,
                'current_language': tts_service.language,
                'current_speed': 'slow' if tts_service.slow else 'normal'
            })
        
        else:
            # Return current settings
            return jsonify({
                'available': True,  # Add this line
                'voices': [  # Add mock voices for now - you can enhance this later
                    {'id': 'en-us', 'name': 'English US', 'gender': 'neutral'},
                    {'id': 'en-gb', 'name': 'English UK', 'gender': 'neutral'}
                ],
                'current_language': tts_service.language,
                'current_speed': 'slow' if tts_service.slow else 'normal',
                'current_rate': 150,  # Add default rate
                'current_volume': 90,  # Add default volume
                'supported_languages': tts_service.get_supported_languages()
            })

    @app.route('/ask_question', methods=['POST'])
    @login_required
    def ask_question():
        data = request.get_json()
        question = data.get('question')
        session_id = data.get('session_id')

        if not question or not session_id:
            return jsonify({'error': 'Missing question or session_id'}), 400

        chat_session = ChatSession.query.get_or_404(session_id)
        if chat_session.user_id != current_user.id:
            return jsonify({'error': 'Access denied'}), 403

        # Save user message to database
        user_message = ChatMessage(message_type='user', content=question, session_id=session_id)
        db.session.add(user_message)
        db.session.commit()

        def generate():
            full_response = ""
            try:
                # Stream the response
                for chunk in rag_engine.stream_answer(chat_session.document_id, question):
                    if chunk:  # Only yield non-empty chunks
                        full_response += chunk
                        yield f"data: {chunk}\n\n"
                        
            except Exception as e:
                error_msg = f"Error: {str(e)}"
                yield f"data: {error_msg}\n\n"
                full_response = error_msg
            finally:
                # Save the complete response to database after streaming
                if full_response.strip():  # Only save if there's actual content
                    ai_message = ChatMessage(
                        message_type='assistant', 
                        content=full_response.strip(), 
                        session_id=session_id
                    )
                    db.session.add(ai_message)
                    db.session.commit()
                
                # Send end-of-stream marker
                yield f"data: [DONE]\n\n"

        return Response(
            stream_with_context(generate()), 
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'X-Accel-Buffering': 'no'  # Disable nginx buffering if applicable
            }
        )

    @app.route('/generate_summary/<int:doc_id>')
    @login_required
    def generate_summary(doc_id):
        document = Document.query.get_or_404(doc_id)
        if document.user_id != current_user.id:
            return jsonify({'error': 'Access denied'}), 403

        # Try to load existing summary from file first
        summary_path = os.path.join(rag_engine.vector_db_path, f"{doc_id}_summary.txt")
        if os.path.exists(summary_path):
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    summary = f.read()
            except Exception as e:
                summary = rag_engine.generate_summary(doc_id)
        else:
            summary = rag_engine.generate_summary(doc_id)

        # Create or get summary session
        session = ChatSession.query.filter_by(
            user_id=current_user.id, 
            document_id=doc_id, 
            session_type='summary'
        ).first()
        
        if not session:
            session = ChatSession(
                session_name=f"Summary of {document.original_filename}", 
                user_id=current_user.id,
                document_id=doc_id, 
                session_type='summary'
            )
            db.session.add(session)
            db.session.commit()

        # Save summary message
        summary_message = ChatMessage(
            message_type='assistant', 
            content=summary, 
            session_id=session.id
        )
        db.session.add(summary_message)
        db.session.commit()
        
        return jsonify({'summary': summary})

    @app.route('/generate_flashcards/<int:doc_id>')
    @login_required
    def generate_flashcards(doc_id):
        document = Document.query.get_or_404(doc_id)
        if document.user_id != current_user.id:
            return jsonify({'error': 'Access denied'}), 403

        # Try to load existing flashcards from file first
        flashcards_path = os.path.join(rag_engine.vector_db_path, f"{doc_id}_flashcards.txt")
        if os.path.exists(flashcards_path):
            try:
                with open(flashcards_path, "r", encoding="utf-8") as f:
                    flashcards = f.read()
            except Exception as e:
                flashcards = rag_engine.generate_flashcards(doc_id)
        else:
            flashcards = rag_engine.generate_flashcards(doc_id)

        # Create or get flashcards session
        session = ChatSession.query.filter_by(
            user_id=current_user.id, 
            document_id=doc_id, 
            session_type='flashcards'
        ).first()
        
        if not session:
            session = ChatSession(
                session_name=f"Flashcards for {document.original_filename}", 
                user_id=current_user.id,
                document_id=doc_id, 
                session_type='flashcards'
            )
            db.session.add(session)
            db.session.commit()

        # Save flashcards message
        flashcards_message = ChatMessage(
            message_type='assistant', 
            content=flashcards, 
            session_id=session.id
        )
        db.session.add(flashcards_message)
        db.session.commit()
        
        return jsonify({'flashcards': flashcards})