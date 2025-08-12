import os
import tempfile
import logging
from typing import Optional
from gtts import gTTS
from flask import send_file
import uuid

class TextToSpeechService:
    def __init__(self, language: str = 'en', slow: bool = False):
        """
        Initialize Google Text-to-Speech service.
        
        Args:
            language: Language code (e.g., 'en' for English, 'es' for Spanish)
            slow: Whether to speak slowly
        """
        self.language = language
        self.slow = slow
        self.logger = logging.getLogger(__name__)
        
    def text_to_speech(self, text: str, output_path: str = None) -> Optional[str]:
        """
        Convert text to speech and save as MP3 file.
        
        Args:
            text: Text to convert to speech
            output_path: Path to save the audio file (optional)
            
        Returns:
            Path to the generated audio file or None if failed
        """
        if not text or not text.strip():
            self.logger.warning("Empty text provided for TTS conversion")
            return None
            
        try:
            # Clean text for better speech output
            clean_text = self._clean_text_for_speech(text)
            
            # Create TTS object
            tts = gTTS(text=clean_text, lang=self.language, slow=self.slow)
            
            # Generate output path if not provided
            if output_path is None:
                # Create a temporary file with unique name
                temp_dir = tempfile.gettempdir()
                output_path = os.path.join(temp_dir, f"tts_{uuid.uuid4().hex}.mp3")
            
            # Save the audio file
            tts.save(output_path)
            self.logger.info(f"TTS audio saved to: {output_path}")
            
            return output_path
            
        except Exception as e:
            self.logger.error(f"Error generating TTS audio: {e}")
            return None
    
    def text_to_speech_bytes(self, text: str) -> Optional[bytes]:
        """
        Convert text to speech and return as bytes.
        
        Args:
            text: Text to convert to speech
            
        Returns:
            Audio data as bytes or None if failed
        """
        try:
            # Generate temporary file
            temp_path = self.text_to_speech(text)
            
            if temp_path and os.path.exists(temp_path):
                # Read file as bytes
                with open(temp_path, 'rb') as f:
                    audio_bytes = f.read()
                
                # Clean up temporary file
                try:
                    os.unlink(temp_path)
                except OSError:
                    self.logger.warning(f"Could not delete temporary file: {temp_path}")
                
                return audio_bytes
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error generating TTS bytes: {e}")
            return None
    
    def _clean_text_for_speech(self, text: str) -> str:
        """
        Clean text to make it more suitable for speech synthesis.
        
        Args:
            text: Raw text
            
        Returns:
            Cleaned text
        """
        import re
        
        # Remove markdown formatting
        text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)  # Remove **bold**
        text = re.sub(r'\*(.*?)\*', r'\1', text)      # Remove *italic*
        text = re.sub(r'`(.*?)`', r'\1', text)        # Remove `code`
        
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', text)
        
        # Clean up excessive whitespace and newlines
        text = re.sub(r'\n+', '. ', text)
        text = re.sub(r'\s+', ' ', text)
        
        # Remove URLs
        text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', '', text)
        
        # Limit length (gTTS has character limits)
        if len(text) > 5000:
            text = text[:4997] + "..."
            self.logger.warning("Text truncated for TTS (length limit)")
        
        return text.strip()
    
    def get_supported_languages(self) -> dict:
        """
        Get list of supported languages.
        
        Returns:
            Dictionary of language codes and names
        """
        # Common languages supported by gTTS
        return {
            'en': 'English',
            'es': 'Spanish',
            'fr': 'French',
            'de': 'German',
            'it': 'Italian',
            'pt': 'Portuguese',
            'ru': 'Russian',
            'ja': 'Japanese',
            'ko': 'Korean',
            'zh': 'Chinese',
            'ar': 'Arabic',
            'hi': 'Hindi',
            'tr': 'Turkish',
            'nl': 'Dutch',
            'sv': 'Swedish',
            'da': 'Danish',
            'no': 'Norwegian',
            'fi': 'Finnish',
            'pl': 'Polish',
            'cs': 'Czech'
        }
    
    def set_language(self, language: str) -> bool:
        """
        Set the TTS language.
        
        Args:
            language: Language code
            
        Returns:
            True if language is supported, False otherwise
        """
        supported_langs = self.get_supported_languages()
        if language in supported_langs:
            self.language = language
            self.logger.info(f"TTS language set to: {supported_langs[language]} ({language})")
            return True
        else:
            self.logger.warning(f"Unsupported language: {language}")
            return False
    
    def set_speed(self, slow: bool) -> None:
        """
        Set the speech speed.
        
        Args:
            slow: True for slow speech, False for normal speed
        """
        self.slow = slow
        speed_desc = "slow" if slow else "normal"
        self.logger.info(f"TTS speed set to: {speed_desc}")