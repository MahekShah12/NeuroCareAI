# from groq import Groq
# from config.settings import GROQ_API_KEY


# class SpeechToText:

#     def __init__(self):

#         self.client = Groq(
#             api_key=GROQ_API_KEY
#         )

#     def transcribe(self, audio_path):

#         with open(audio_path, "rb") as audio_file:

#             transcription = self.client.audio.transcriptions.create(

#                 file=audio_file,

#                 model="whisper-large-v3"
#             )

#         return transcription.text



# class SpeechToText:

#     def __init__(self):

#         self.recognizer = sr.Recognizer()

#     def transcribe(self, audio_path):

#         try:

#             with sr.AudioFile(audio_path) as source:

#                 audio = self.recognizer.record(source)

#             text = self.recognizer.recognize_google(
#                 audio
#             )

#             return text

#         except Exception as e:

#             print(
#                 f"Speech Recognition Error: {e}"
#             )

#             return ""\\\\
    
    
# from groq import Groq
# from config.settings import GROQ_API_KEY


# class SpeechToText:

#     def __init__(self):

#         self.client = Groq(
#             api_key=GROQ_API_KEY
#         )

#     def transcribe(self, audio_path):

#         with open(audio_path, "rb") as audio_file:

#             transcription = (
#                 self.client.audio.transcriptions.create(
#                     file=audio_file,
#                     model="whisper-large-v3"
#                 )
#             )

#         return transcription.text






#finalll\
import speech_recognition as sr


class SpeechToText:

    def __init__(self):
        self.recognizer = sr.Recognizer()

    def transcribe(self, audio_path):
        """
        Convert recorded WAV audio to text using Google's
        free Speech Recognition API.
        """

        try:
            with sr.AudioFile(audio_path) as source:

                # Optional: reduce background noise
                self.recognizer.adjust_for_ambient_noise(source, duration=0.3)

                audio = self.recognizer.record(source)

            text = self.recognizer.recognize_google(audio)

            return text

        except sr.UnknownValueError:
            return ""

        except sr.RequestError as e:
            return f"Speech Recognition service error: {e}"

        except Exception as e:
            return f"Speech Recognition Error: {e}"