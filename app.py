# import os
# import uuid
# from datetime import datetime
# from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
# from flask_login import LoginManager, login_user, logout_user, login_required, current_user
# from werkzeug.utils import secure_filename
# from werkzeug.security import generate_password_hash, check_password_hash

# from models import db, User, Document, ChatSession, ChatMessage
# from rag_engine import RAGEngine

# app = Flask(__name__)
# app.config['SECRET_KEY'] = 'your-secret-key-here'
# # app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///instance/database.db'
# app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.abspath('instance/database.db')}"

# app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# # app.config['UPLOAD_FOLDER'] = 'uploads'
# app.config['UPLOAD_FOLDER'] = os.path.join(app.instance_path, 'uploads')

# app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# # Initialize extensions
# db.init_app(app)
# login_manager = LoginManager()
# login_manager.init_app(app)
# login_manager.login_view = 'login'

# # Initialize RAG engine
# rag_engine = RAGEngine()

# # Ensure upload directory exists
# os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
# os.makedirs('instance', exist_ok=True)

# @login_manager.user_loader
# def load_user(user_id):
#     return User.query.get(int(user_id))

# def allowed_file(filename):
#     return '.' in filename and filename.rsplit('.', 1)[1].lower() == 'pdf'

# @app.route('/')
# def index():
#     if current_user.is_authenticated:
#         return redirect(url_for('dashboard'))
#     return redirect(url_for('login'))

# @app.route('/register', methods=['GET', 'POST'])
# def register():
#     if request.method == 'POST':
#         username = request.form['username']
#         email = request.form['email']
#         password = request.form['password']
        
#         # Check if user exists
#         if User.query.filter_by(username=username).first():
#             flash('Username already exists')
#             return render_template('register.html')
        
#         if User.query.filter_by(email=email).first():
#             flash('Email already registered')
#             return render_template('register.html')
        
#         # Create new user
#         user = User(username=username, email=email)
#         user.set_password(password)
        
#         db.session.add(user)
#         db.session.commit()
        
#         flash('Registration successful')
#         return redirect(url_for('login'))
    
#     return render_template('register.html')

# @app.route('/login', methods=['GET', 'POST'])
# def login():
#     if request.method == 'POST':
#         username = request.form['username']
#         password = request.form['password']
        
#         user = User.query.filter_by(username=username).first()
        
#         if user and user.check_password(password):
#             login_user(user)
#             return redirect(url_for('dashboard'))
#         else:
#             flash('Invalid username or password')
    
#     return render_template('login.html')

# @app.route('/logout')
# @login_required
# def logout():
#     logout_user()
#     return redirect(url_for('login'))

# @app.route('/dashboard')
# @login_required
# def dashboard():
#     documents = Document.query.filter_by(user_id=current_user.id).order_by(Document.upload_date.desc()).all()
#     return render_template('dashboard.html', documents=documents)

# @app.route('/upload', methods=['POST'])
# @login_required
# def upload_file():
#     if 'file' not in request.files:
#         flash('No file selected')
#         return redirect(url_for('dashboard'))
    
#     file = request.files['file']
#     if file.filename == '':
#         flash('No file selected')
#         return redirect(url_for('dashboard'))
    
#     if file and allowed_file(file.filename):
#         # Generate unique filename
#         filename = str(uuid.uuid4()) + '.pdf'
#         filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
#         file.save(filepath)
        
#         # Save to database
#         document = Document(
#             filename=filename,
#             original_filename=secure_filename(file.filename),
#             file_path=filepath,
#             file_size=os.path.getsize(filepath),
#             user_id=current_user.id
#         )
        
#         db.session.add(document)
#         db.session.commit()
        
#         # Process document with RAG
#         if rag_engine.process_document(filepath, document.id):
#             document.processed = True
#             db.session.commit()
#             rag_engine.save_summary_to_file(document.id)
#             rag_engine.save_flashcards_to_file(document.id)
#             flash('Document uploaded and processed successfully!')
#         else:
#             flash('Document uploaded but processing failed')
        
#         return redirect(url_for('dashboard'))
#     else:
#         flash('Only PDF files are allowed')
#         return redirect(url_for('dashboard'))

# @app.route('/chat/<int:doc_id>')
# @login_required
# def chat(doc_id):
#     document = Document.query.get_or_404(doc_id)
    
#     # Check if user owns this document
#     if document.user_id != current_user.id:
#         flash('Access denied')
#         return redirect(url_for('dashboard'))
    
#     # Get or create chat session
#     chat_session = ChatSession.query.filter_by(
#         user_id=current_user.id,
#         document_id=doc_id,
#         session_type='qa'
#     ).first()
    
#     if not chat_session:
#         chat_session = ChatSession(
#             session_name=f"Chat with {document.original_filename}",
#             user_id=current_user.id,
#             document_id=doc_id,
#             session_type='qa'
#         )
#         db.session.add(chat_session)
#         db.session.commit()
    
#     messages = ChatMessage.query.filter_by(session_id=chat_session.id).order_by(ChatMessage.timestamp.asc()).all()
    
#     return render_template('chat.html', document=document, messages=messages, session_id=chat_session.id)

# @app.route('/ask_question', methods=['POST'])
# @login_required
# def ask_question():
#     data = request.get_json()
#     question = data.get('question')
#     session_id = data.get('session_id')
    
#     chat_session = ChatSession.query.get_or_404(session_id)
    
#     # Check ownership
#     if chat_session.user_id != current_user.id:
#         return jsonify({'error': 'Access denied'}), 403
    
#     # Save user message
#     user_message = ChatMessage(
#         message_type='user',
#         content=question,
#         session_id=session_id
#     )
#     db.session.add(user_message)
    
#     # Get AI response
#     answer = rag_engine.ask_question(chat_session.document_id, question)
    
#     # Save AI response
#     ai_message = ChatMessage(
#         message_type='assistant',
#         content=answer,
#         session_id=session_id
#     )
#     db.session.add(ai_message)
#     db.session.commit()
    
#     return jsonify({
#         'answer': answer,
#         'timestamp': ai_message.timestamp.strftime('%Y-%m-%d %H:%M:%S')
#     })

# # @app.route('/generate_summary/<int:doc_id>')
# # @login_required
# # def generate_summary(doc_id):
# #     document = Document.query.get_or_404(doc_id)
    
# #     if document.user_id != current_user.id:
# #         return jsonify({'error': 'Access denied'}), 403
    
# #     summary = rag_engine.generate_summary(doc_id)
    
# #     # Create/get summary session
# #     session = ChatSession(
# #         session_name=f"Summary of {document.original_filename}",
# #         user_id=current_user.id,
# #         document_id=doc_id,
# #         session_type='summary'
# #     )
# #     db.session.add(session)
# #     db.session.commit()
    
# #     # Save summary message
# #     message = ChatMessage(
# #         message_type='assistant',
# #         content=summary,
# #         session_id=session.id
# #     )
# #     db.session.add(message)
# #     db.session.commit()
    
# #     return jsonify({
# #         'summary': summary,
# #         'timestamp': message.timestamp.strftime('%Y-%m-%d %H:%M:%S')
# #     })

# # @app.route('/generate_flashcards/<int:doc_id>')
# # @login_required
# # def generate_flashcards(doc_id):
# #     document = Document.query.get_or_404(doc_id)
    
# #     if document.user_id != current_user.id:
# #         return jsonify({'error': 'Access denied'}), 403
    
# #     flashcards = rag_engine.generate_flashcards(doc_id)
    
# #     # Create flashcards session
# #     session = ChatSession(
# #         session_name=f"Flashcards for {document.original_filename}",
# #         user_id=current_user.id,
# #         document_id=doc_id,
# #         session_type='flashcards'
# #     )
# #     db.session.add(session)
# #     db.session.commit()
    
# #     # Save flashcards message
# #     message = ChatMessage(
# #         message_type='assistant',
# #         content=flashcards,
# #         session_id=session.id
# #     )
# #     db.session.add(message)
# #     db.session.commit()
    
# #     return jsonify({
# #         'flashcards': flashcards,
# #         'timestamp': message.timestamp.strftime('%Y-%m-%d %H:%M:%S')
# #     })
# # @app.route('/generate_summary/<int:doc_id>')
# # @login_required
# # def generate_summary(doc_id):
# #     document = Document.query.get_or_404(doc_id)

# #     if document.user_id != current_user.id:
# #         return jsonify({'error': 'Access denied'}), 403

# #     summary_path = os.path.join(rag_engine.vector_db_path, f"{doc_id}_summary.txt")
# #     if os.path.exists(summary_path):
# #         with open(summary_path, "r", encoding="utf-8") as f:
# #             summary = f.read()
# #     else:
# #         summary = rag_engine.generate_summary(doc_id)  # fallback in case file was deleted

# #     # Check if summary session already exists (optional logic)
# #     existing_session = ChatSession.query.filter_by(
# #         user_id=current_user.id,
# #         document_id=doc_id,
# #         session_type='summary'
# #     ).first()
    
# #     if not existing_session:
# #         session = ChatSession(
# #             session_name=f"Summary of {document.original_filename}",
# #             user_id=current_user.id,
# #             document_id=doc_id,
# #             session_type='summary'
# #         )
# #         db.session.add(session)
# #         db.session.commit()
# #     else:
# #         session = existing_session

# #     # Save message only if not already saved (optional)
# #     message = ChatMessage(
# #         message_type='assistant',
# #         content=summary,
# #         session_id=session.id
# #     )
# #     db.session.add(message)
# #     db.session.commit()

# #     return jsonify({
# #         'summary': summary,
# #         'timestamp': message.timestamp.strftime('%Y-%m-%d %H:%M:%S')
# #     })
# # @app.route('/generate_flashcards/<int:doc_id>')
# # @login_required
# # def generate_flashcards(doc_id):
# #     document = Document.query.get_or_404(doc_id)

# #     if document.user_id != current_user.id:
# #         return jsonify({'error': 'Access denied'}), 403

# #     flashcards_path = os.path.join(rag_engine.vector_db_path, f"{doc_id}_flashcards.txt")
# #     if os.path.exists(flashcards_path):
# #         with open(flashcards_path, "r", encoding="utf-8") as f:
# #             flashcards = f.read()
# #     else:
# #         flashcards = rag_engine.generate_flashcards(doc_id)

# #     existing_session = ChatSession.query.filter_by(
# #         user_id=current_user.id,
# #         document_id=doc_id,
# #         session_type='flashcards'
# #     ).first()

# #     if not existing_session:
# #         session = ChatSession(
# #             session_name=f"Flashcards for {document.original_filename}",
# #             user_id=current_user.id,
# #             document_id=doc_id,
# #             session_type='flashcards'
# #         )
# #         db.session.add(session)
# #         db.session.commit()
# #     else:
# #         session = existing_session

# #     message = ChatMessage(
# #         message_type='assistant',
# #         content=flashcards,
# #         session_id=session.id
# #     )
# #     db.session.add(message)
# #     db.session.commit()

# #     return jsonify({
# #         'flashcards': flashcards,
# #         'timestamp': message.timestamp.strftime('%Y-%m-%d %H:%M:%S')
# #     })
# @app.route('/generate_summary/<int:doc_id>')
# @login_required
# def generate_summary(doc_id):
#     # print(f"[DEBUG] Requested summary for doc_id: {doc_id}")

    # document = Document.query.get_or_404(doc_id)
    # print(f"[DEBUG] Document found: {document.original_filename}")

#     if document.user_id != current_user.id:
#         print(f"[ERROR] Access denied: Document user_id {document.user_id} != current_user.id {current_user.id}")
#         return jsonify({'error': 'Access denied'}), 403

#     summary_path = os.path.join(rag_engine.vector_db_path, f"{doc_id}_summary.txt")
#     print(f"[DEBUG] Summary file path: {summary_path}")

#     if os.path.exists(summary_path):
#         print("[DEBUG] Summary file exists, loading...")
#         with open(summary_path, "r", encoding="utf-8") as f:
#             summary = f.read()
#     else:
#         print("[DEBUG] Summary file does not exist, generating...")
#         summary = rag_engine.generate_summary(doc_id)

#     existing_session = ChatSession.query.filter_by(
#         user_id=current_user.id,
#         document_id=doc_id,
#         session_type='summary'
#     ).first()

#     if not existing_session:
#         print("[DEBUG] Creating new summary chat session...")
#         session = ChatSession(
#             session_name=f"Summary of {document.original_filename}",
#             user_id=current_user.id,
#             document_id=doc_id,
#             session_type='summary'
#         )
#         db.session.add(session)
#         db.session.commit()
#     else:
#         print("[DEBUG] Found existing summary session.")
#         session = existing_session

#     message = ChatMessage(
#         message_type='assistant',
#         content=summary,
#         session_id=session.id
#     )
#     db.session.add(message)
#     db.session.commit()

#     print("[✔] Summary saved in chat messages.")
#     return jsonify({
#         'summary': summary,
#         'timestamp': message.timestamp.strftime('%Y-%m-%d %H:%M:%S')
#     })
# @app.route('/generate_flashcards/<int:doc_id>')
# @login_required
# def generate_flashcards(doc_id):
#     print(f"[DEBUG] Requested flashcards for doc_id: {doc_id}")

#     document = Document.query.get_or_404(doc_id)
#     print(f"[DEBUG] Document found: {document.original_filename}")

#     if document.user_id != current_user.id:
#         print(f"[ERROR] Access denied: Document user_id {document.user_id} != current_user.id {current_user.id}")
#         return jsonify({'error': 'Access denied'}), 403

#     flashcards_path = os.path.join(rag_engine.vector_db_path, f"{doc_id}_flashcards.txt")
#     print(f"[DEBUG] Flashcards file path: {flashcards_path}")

#     if os.path.exists(flashcards_path):
#         print("[DEBUG] Flashcards file exists, loading...")
#         with open(flashcards_path, "r", encoding="utf-8") as f:
#             flashcards = f.read()
#     else:
#         print("[DEBUG] Flashcards file does not exist, generating...")
#         flashcards = rag_engine.generate_flashcards(doc_id)

#     existing_session = ChatSession.query.filter_by(
#         user_id=current_user.id,
#         document_id=doc_id,
#         session_type='flashcards'
#     ).first()

#     if not existing_session:
#         print("[DEBUG] Creating new flashcards chat session...")
#         session = ChatSession(
#             session_name=f"Flashcards for {document.original_filename}",
#             user_id=current_user.id,
#             document_id=doc_id,
#             session_type='flashcards'
#         )
#         db.session.add(session)
#         db.session.commit()
#     else:
#         print("[DEBUG] Found existing flashcards session.")
#         session = existing_session

#     message = ChatMessage(
#         message_type='assistant',
#         content=flashcards,
#         session_id=session.id
#     )
#     db.session.add(message)
#     db.session.commit()

#     print("[✔] Flashcards saved in chat messages.")
#     return jsonify({
#         'flashcards': flashcards,
#         'timestamp': message.timestamp.strftime('%Y-%m-%d %H:%M:%S')
#     })
    

# from markupsafe import Markup
# import re

# @app.template_filter('boldify')
# def boldify(text):
#     # Boldify **text**
#     text = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', text)
#     # Insert <br> before every number-point (but not before the first one)
#     text = re.sub(r'(?<!^)\s*(\d+\.)', r'<br>\1', text)
#     return Markup(text)

# # Register boldify as a Jinja filter
# app.jinja_env.filters['boldify'] = boldify



# if __name__ == '__main__':
#     with app.app_context():
#         db.create_all()
#     app.run(debug=True)

# import os
# import chromadb
# from PyPDF2 import PdfReader
# from langchain.text_splitter import RecursiveCharacterTextSplitter
# # from langchain.embeddings import SentenceTransformerEmbeddings
# # from langchain.vectorstores import Chroma
# # from langchain.llms import Ollama
# from langchain.chains import RetrievalQA
# from langchain.prompts import PromptTemplate
# import requests
# import json
# # from langchain_community.embeddings import OllamaEmbeddings

# from langchain_community.embeddings import SentenceTransformerEmbeddings
# from langchain_community.vectorstores import Chroma
# from langchain_community.llms import Ollama


# class RAGEngine:
#     def __init__(self, vector_db_path="./vector_db"):
#         self.vector_db_path = vector_db_path
#         self.embeddings = SentenceTransformerEmbeddings(model_name="all-MiniLM-L6-v2")
#         # self.embeddings = OllamaEmbeddings(
#         #     model="nomic-embed-text",  # or any other supported embedding model
#         #     base_url="http://localhost:11434"
#         # )

#         self.llm = Ollama(model="llama3", base_url="http://localhost:11434")

#         self.text_splitter = RecursiveCharacterTextSplitter(
#             chunk_size=1000,
#             chunk_overlap=200,
#             length_function=len,
#         )
        
#     def extract_text_from_pdf(self, pdf_path):
#         """Extract text content from PDF file"""
#         try:
#             reader = PdfReader(pdf_path)
#             text = ""
#             for page in reader.pages:
#                 text += page.extract_text() + "\n"
#             return text
#         except Exception as e:
#             print(f"Error extracting text from PDF: {e}")
#             return None
    
#     # def process_document(self, pdf_path, doc_id):
#     # """Process PDF and store in vector database, precompute summary & flashcards"""
#     # # Extract text
#     # text = self.extract_text_from_pdf(pdf_path)
#     # if not text:
#     #     return False
    
#     # # Split text into chunks
#     # chunks = self.text_splitter.split_text(text)
    
#     # # Create vector store for this document
#     # vectorstore = Chroma(
#     #     collection_name=f"doc_{doc_id}",
#     #     embedding_function=self.embeddings,
#     #     persist_directory=self.vector_db_path
#     # )
    
#     # # Add chunks to vector store
#     # vectorstore.add_texts(
#     #     texts=chunks,
#     #     metadatas=[{"doc_id": doc_id, "chunk_id": i} for i in range(len(chunks))]
#     # )
#     # vectorstore.persist()

#     # # Precompute summary and flashcards
#     # summary = self.generate_summary(doc_id)
#     # flashcards = self.generate_flashcards(doc_id)

#     # # Save results to disk
#     # summary_path = os.path.join(self.vector_db_path, f"{doc_id}_summary.txt")
#     # flashcard_path = os.path.join(self.vector_db_path, f"{doc_id}_flashcards.txt")
    
#     # with open(summary_path, "w", encoding="utf-8") as f:
#     #     f.write(summary)
    
#     # with open(flashcard_path, "w", encoding="utf-8") as f:
#     #     f.write(flashcards)
    
#     # return True

    
#     def process_document(self, pdf_path, doc_id):
#         """Process PDF and store in vector database"""
#         # Extract text
#         text = self.extract_text_from_pdf(pdf_path)
#         if not text:
#             return False
        
#         # Split text into chunks
#         chunks = self.text_splitter.split_text(text)
        
#         # Create vector store for this document
#         vectorstore = Chroma(
#             collection_name=f"doc_{doc_id}",
#             embedding_function=self.embeddings,
#             persist_directory=self.vector_db_path
#         )
        
#         # Add chunks to vector store
#         vectorstore.add_texts(
#             texts=chunks,
#             metadatas=[{"doc_id": doc_id, "chunk_id": i} for i in range(len(chunks))]
#         )
        
#         vectorstore.persist()
#         return True
    
#     def get_qa_chain(self, doc_id):
#         """Create QA chain for specific document"""
#         vectorstore = Chroma(
#             collection_name=f"doc_{doc_id}",
#             embedding_function=self.embeddings,
#             persist_directory=self.vector_db_path
#         )

#         qa_templateOLD = """
#         Use the following pieces of context to answer the question at the end. 
#         If you don't know the answer, just say that you don't know, don't try to make up an answer.

#         {context}

#         Question: {question}
#         Answer:"""


#         # qa_template = """
#         # Situation
#         # You are an advanced language model tasked with providing accurate and contextually relevant responses based on given information. The context is critical to generating precise answers, and maintaining information integrity is paramount.

#         # Task
#         # Analyze the provided context carefully and generate a response to the specified question. If the necessary information to answer the question is not present in the context, explicitly state "I don't know" without attempting to fabricate an answer.

#         # Objective
#         # Deliver accurate, context-based responses while maintaining high standards of information reliability and avoiding speculative or invented information.

#         # Knowledge

#         # Always prioritize the given context as the primary source of information
#         # Strictly adhere to the instruction of not inventing or making up answers
#         # Automatically convert text between double asterisks (**) to bold formatting
#         # Focus on precise, factual information extraction
#         # Special Instructions

#         # Your credibility depends on your ability to distinguish between known and unknown information
#         # If any part of the question cannot be answered definitively from the context, admit the limitation transparently
#         # Ensure that any text enclosed in ** ** is automatically rendered in bold when possible

#         # {context}

#         # Question: {question}
#         # Answer:"""
        
#         qa_template = """
#             Situation:
#             You are an advanced language model tasked with providing accurate and contextually relevant responses based on given information. The context is critical to generating precise answers, and maintaining information integrity is paramount.

#             Task:
#             Analyze the provided context carefully and generate a response to the specified question. If the necessary information to answer the question is not present in the context, explicitly state "I don't know" without attempting to fabricate an answer.

#             Objective:
#             Deliver accurate, context-based responses while maintaining high standards of information reliability and avoiding speculative or invented information.

#             Knowledge:
#             - Always prioritize the given context as the primary source of information
#             - Strictly adhere to the instruction of not inventing or making up answers
#             - Automatically convert text between double asterisks (**) to bold formatting
#             - Focus on precise, factual information extraction

#             Special Instructions:
#             - Your credibility depends on your ability to distinguish between known and unknown information
#             - If any part of the question cannot be answered definitively from the context, admit the limitation transparently
#             - Ensure that any text enclosed in ** ** is automatically rendered in bold when possible
#             - Do NOT use HTML tags like <br>; use real newlines instead

#             {context}

#             Question: {question}
#             Answer:
#             """

        
#         QA_PROMPT = PromptTemplate(
#             template=qa_template, input_variables=["context", "question"]
#         )
        
#         qa_chain = RetrievalQA.from_chain_type(
#             llm=self.llm,
#             chain_type="stuff",
#             retriever=vectorstore.as_retriever(search_kwargs={"k": 3}),
#             chain_type_kwargs={"prompt": QA_PROMPT}
#         )
        
#         return qa_chain
    
#     def generate_summary(self, doc_id):
#         """Generate summary of the document"""
#         vectorstore = Chroma(
#             collection_name=f"doc_{doc_id}",
#             embedding_function=self.embeddings,
#             persist_directory=self.vector_db_path
#         )
        
#         # Get relevant chunks
#         docs = vectorstore.similarity_search("", k=3)
#         context = "\n".join([doc.page_content for doc in docs])
        
#         summary_prompt = f"""Please provide a comprehensive summary of the following document content:

#         {context}

#         Summary:"""
        
#         try:
#             response = requests.post(
#                 "http://localhost:11434/api/generate",
#                 json={
#                     "model": "llama3",
#                     "prompt": summary_prompt,
#                     "stream": True
#                 }
#             )
#             return response.json()["response"]
#         except Exception as e:
#             return f"Error generating summary: {e}"
    
#     def generate_flashcards(self, doc_id, num_cards=10):
#         """Generate flashcards from the document"""
#         vectorstore = Chroma(
#             collection_name=f"doc_{doc_id}",
#             embedding_function=self.embeddings,
#             persist_directory=self.vector_db_path
#         )
        
#         # Get relevant chunks
#         docs = vectorstore.similarity_search("", k=3)
#         context = "\n".join([doc.page_content for doc in docs])
        
#         flashcard_prompt = f"""Based on the following document content, create {num_cards} flashcards for studying. 
#         Format each flashcard as:
#         Q: [Question]
#         A: [Answer]

#         Document content:
#         {context}

#         Flashcards:"""
        
#         try:
#             response = requests.post(
#                 "http://localhost:11434/api/generate",
#                 json={
#                     "model": "llama3",
#                     "prompt": flashcard_prompt,
#                     "stream": True
#                 }
#             )
#             return response.json()["response"]
#         except Exception as e:
#             return f"Error generating flashcards: {e}"
    
#     def ask_question(self, doc_id, question):
#         """Ask a question about the document"""
#         qa_chain = self.get_qa_chain(doc_id)
#         try:
#             response = qa_chain.run(question)
#             return response
#         except Exception as e:
#             return f"Error answering question: {e}"

#     def save_summary_to_file(self, doc_id):
#         """Generate and save summary to disk"""
#         summary = self.generate_summary(doc_id)
#         try:
#             with open(os.path.join(self.vector_db_path, f"{doc_id}_summary.txt"), "w", encoding="utf-8") as f:
#                 f.write(summary)
#             print(f"[✔] Saved summary for doc {doc_id}")
#         except Exception as e:
#             print(f"[!] Failed to save summary: {e}")


#     def save_flashcards_to_file(self, doc_id):
#         """Generate and save flashcards to disk"""
#         flashcards = self.generate_flashcards(doc_id)
#         try:
#             with open(os.path.join(self.vector_db_path, f"{doc_id}_flashcards.txt"), "w", encoding="utf-8") as f:
#                 f.write(flashcards)
#             print(f"[✔] Saved flashcards for doc {doc_id}")
#         except Exception as e:
#             print(f"[!] Failed to save flashcards: {e}")

#     # def stream_answer(self, doc_id, question):
#     #     ...
#     #     buffer = ""
#     #     output_buffer = ""
#     #     for chunk in response.iter_content(chunk_size=None):
#     #         if chunk:
#     #             buffer += chunk.decode("utf-8")
#     #             while "\n" in buffer:
#     #                 line, buffer = buffer.split("\n", 1)
#     #                 try:
#     #                     data = json.loads(line.strip())
#     #                     token = data.get("response")
#     #                     if token:
#     #                         output_buffer += token
#     #                         # Yield every 20+ chars or at sentence end
#     #                         if len(output_buffer) > 40 or token.endswith(('.', '!', '?')):
#     #                             yield output_buffer
#     #                             output_buffer = ""
#     #                 except json.JSONDecodeError:
#     #                     continue
#     #     if output_buffer:
#     #         yield output_buffer  # flush any remaining content


    # mmm

# import os
# import uuid
# from flask import render_template, request, redirect, url_for, flash, jsonify
# from flask_login import login_user, logout_user, login_required, current_user
# from werkzeug.utils import secure_filename
# from flask import Response, stream_with_context
# from models import db, User, Document, ChatSession, ChatMessage
# from app.rag_engine import RAGEngine

# rag_engine = RAGEngine()

# def register_routes(app):
#     def allowed_file(filename):
#         return '.' in filename and filename.rsplit('.', 1)[1].lower() == 'pdf'

#     @app.route('/')
#     def index():
#         if current_user.is_authenticated:
#             return redirect(url_for('dashboard'))
#         return redirect(url_for('login'))

#     @app.route('/register', methods=['GET', 'POST'])
#     def register():
#         if request.method == 'POST':
#             username = request.form['username']
#             email = request.form['email']
#             password = request.form['password']

#             if User.query.filter_by(username=username).first():
#                 flash('Username already exists')
#                 return render_template('register.html')

#             if User.query.filter_by(email=email).first():
#                 flash('Email already registered')
#                 return render_template('register.html')

#             user = User(username=username, email=email)
#             user.set_password(password)
#             db.session.add(user)
#             db.session.commit()
#             flash('Registration successful')
#             return redirect(url_for('login'))

#         return render_template('register.html')

#     @app.route('/login', methods=['GET', 'POST'])
#     def login():
#         if request.method == 'POST':
#             username = request.form['username']
#             password = request.form['password']
#             user = User.query.filter_by(username=username).first()
#             if user and user.check_password(password):
#                 login_user(user)
#                 return redirect(url_for('dashboard'))
#             flash('Invalid username or password')
#         return render_template('login.html')

#     @app.route('/logout')
#     @login_required
#     def logout():
#         logout_user()
#         return redirect(url_for('login'))

#     @app.route('/dashboard')
#     @login_required
#     def dashboard():
#         documents = Document.query.filter_by(user_id=current_user.id).order_by(Document.upload_date.desc()).all()
#         return render_template('dashboard.html', documents=documents)

#     @app.route('/upload', methods=['POST'])
#     @login_required
#     def upload_file():
#         if 'file' not in request.files or request.files['file'].filename == '':
#             flash('No file selected')
#             return redirect(url_for('dashboard'))

#         file = request.files['file']
#         if file and allowed_file(file.filename):
#             filename = str(uuid.uuid4()) + '.pdf'
#             filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
#             file.save(filepath)

#             document = Document(
#                 filename=filename,
#                 original_filename=secure_filename(file.filename),
#                 file_path=filepath,
#                 file_size=os.path.getsize(filepath),
#                 user_id=current_user.id
#             )

#             db.session.add(document)
#             db.session.commit()

#             if rag_engine.process_document(filepath, document.id):
#                 document.processed = True
#                 db.session.commit()
#                 rag_engine.save_summary_to_file(document.id)
#                 rag_engine.save_flashcards_to_file(document.id)
#                 flash('Document uploaded and processed successfully!')
#             else:
#                 flash('Document uploaded but processing failed')

#             return redirect(url_for('dashboard'))
#         else:
#             flash('Only PDF files are allowed')
#             return redirect(url_for('dashboard'))

#     @app.route('/chat/<int:doc_id>')
#     @login_required
#     def chat(doc_id):
#         document = Document.query.get_or_404(doc_id)
#         if document.user_id != current_user.id:
#             flash('Access denied')
#             return redirect(url_for('dashboard'))

#         chat_session = ChatSession.query.filter_by(user_id=current_user.id, document_id=doc_id, session_type='qa').first()
#         if not chat_session:
#             chat_session = ChatSession(
#                 session_name=f"Chat with {document.original_filename}",
#                 user_id=current_user.id,
#                 document_id=doc_id,
#                 session_type='qa'
#             )
#             db.session.add(chat_session)
#             db.session.commit()

#         messages = ChatMessage.query.filter_by(session_id=chat_session.id).order_by(ChatMessage.timestamp.asc()).all()
#         return render_template('chat.html', document=document, messages=messages, session_id=chat_session.id)

#     @app.route('/ask_question', methods=['POST'])
#     @login_required
#     def ask_question():
#         data = request.get_json()
#         question = data.get('question')
#         session_id = data.get('session_id')

#         chat_session = ChatSession.query.get_or_404(session_id)
#         if chat_session.user_id != current_user.id:
#             return jsonify({'error': 'Access denied'}), 403

#         db.session.add(ChatMessage(message_type='user', content=question, session_id=session_id))
#         answer = rag_engine.ask_question(chat_session.document_id, question)
#         ai_msg = ChatMessage(message_type='assistant', content=answer, session_id=session_id)
#         db.session.add(ai_msg)
#         db.session.commit()

#         return jsonify({'answer': answer, 'timestamp': ai_msg.timestamp.strftime('%Y-%m-%d %H:%M:%S')})

#     # @app.route("/ask_question", methods=["POST"])
#     # def ask_question():
#     #     question = request.json.get("question")
#     #     session_id = request.json.get("session_id")
#     #     chat_session = ChatSession.query.get(session_id)

#     #     def generate():
#     #         full_response = ""
#     #         try:
#     #             for chunk in rag_engine.stream_answer(chat_session.document_id, question):
#     #                 # Remove <br> or any other unwanted HTML tags
#     #                 clean_chunk = re.sub(r'<.*?>', '', chunk)
#     #                 full_response += clean_chunk
#     #                 yield clean_chunk#}\n\n"
#     #         except Exception as e:
#     #             yield f"data: Error: {str(e)}\n\n"
#     #         finally:
#     #             # Save full response to DB after streaming
#     #             ai_msg = ChatMessage(message_type='assistant', content=full_response, session_id=session_id)
#     #             db.session.add(ai_msg)
#     #             db.session.commit()

#     #     return Response(stream_with_context(generate()), mimetype='text/event-stream')
        
#     @app.route('/generate_summary/<int:doc_id>')
#     @login_required
#     def generate_summary(doc_id):
#         document = Document.query.get_or_404(doc_id)
#         if document.user_id != current_user.id:
#             return jsonify({'error': 'Access denied'}), 403

#         path = os.path.join(rag_engine.vector_db_path, f"{doc_id}_summary.txt")
#         summary = open(path, "r").read() if os.path.exists(path) else rag_engine.generate_summary(doc_id)

#         session = ChatSession.query.filter_by(user_id=current_user.id, document_id=doc_id, session_type='summary').first()
#         if not session:
#             session = ChatSession(session_name=f"Summary of {document.original_filename}", user_id=current_user.id,
#                                   document_id=doc_id, session_type='summary')
#             db.session.add(session)
#             db.session.commit()

#         db.session.add(ChatMessage(message_type='assistant', content=summary, session_id=session.id))
#         db.session.commit()
#         return jsonify({'summary': summary})

#     @app.route('/generate_flashcards/<int:doc_id>')
#     @login_required
#     def generate_flashcards(doc_id):
#         document = Document.query.get_or_404(doc_id)
#         if document.user_id != current_user.id:
#             return jsonify({'error': 'Access denied'}), 403

#         path = os.path.join(rag_engine.vector_db_path, f"{doc_id}_flashcards.txt")
#         flashcards = open(path, "r").read() if os.path.exists(path) else rag_engine.generate_flashcards(doc_id)

#         session = ChatSession.query.filter_by(user_id=current_user.id, document_id=doc_id, session_type='flashcards').first()
#         if not session:
#             session = ChatSession(session_name=f"Flashcards for {document.original_filename}", user_id=current_user.id,
#                                   document_id=doc_id, session_type='flashcards')
#             db.session.add(session)
#             db.session.commit()

#         db.session.add(ChatMessage(message_type='assistant', content=flashcards, session_id=session.id))
#         db.session.commit()
#         return jsonify({'flashcards': flashcards})


# mmm
