import whisper
import os
import tempfile
import logging
from typing import Optional

class SpeechToTextService:
    def __init__(self, model_name: str = "base"):
        """
        Initialize Whisper model for speech-to-text conversion.
        
        Model options (by size and quality):
        - tiny: Fastest, lowest quality
        - base: Good balance (recommended for local use)
        - small: Better quality, slower
        - medium: Even better quality, much slower
        - large: Best quality, very slow
        """
        self.model_name = model_name
        self.model = None
        self.logger = logging.getLogger(__name__)
        
    def load_model(self):
        """Load the Whisper model lazily to save memory"""
        if self.model is None:
            try:
                self.logger.info(f"Loading Whisper model: {self.model_name}")
                self.model = whisper.load_model(self.model_name)
                self.logger.info("Whisper model loaded successfully")
            except Exception as e:
                self.logger.error(f"Failed to load Whisper model: {e}")
                raise e
    
    def transcribe_audio(self, audio_file_path: str) -> Optional[str]:
        """
        Transcribe audio file to text using Whisper
        
        Args:
            audio_file_path: Path to the audio file
            
        Returns:
            Transcribed text or None if failed
        """
        try:
            # Load model if not already loaded
            self.load_model()
            
            # Transcribe audio
            self.logger.info(f"Transcribing audio file: {audio_file_path}")
            result = self.model.transcribe(audio_file_path)
            
            # Extract text from result
            transcribed_text = result["text"].strip()
            self.logger.info("Audio transcription completed successfully")
            
            return transcribed_text
            
        except Exception as e:
            self.logger.error(f"Error transcribing audio: {e}")
            return None
    
    def transcribe_from_bytes(self, audio_bytes: bytes, file_extension: str = "wav") -> Optional[str]:
        """
        Transcribe audio from bytes data
        
        Args:
            audio_bytes: Audio data as bytes
            file_extension: File extension (wav, mp3, m4a, etc.)
            
        Returns:
            Transcribed text or None if failed
        """
        try:
            # Create temporary file
            with tempfile.NamedTemporaryFile(suffix=f".{file_extension}", delete=False) as temp_file:
                temp_file.write(audio_bytes)
                temp_file_path = temp_file.name
            
            # Transcribe the temporary file
            result = self.transcribe_audio(temp_file_path)
            
            # Clean up temporary file
            try:
                os.unlink(temp_file_path)
            except OSError:
                self.logger.warning(f"Could not delete temporary file: {temp_file_path}")
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error transcribing audio from bytes: {e}")
            return None
    
    def get_supported_formats(self) -> list:
        """Return list of supported audio formats"""
        return [
            "wav", "mp3", "m4a", "ogg", "flac", 
            "aac", "wma", "mp4", "mov", "avi", "webm"
        ]