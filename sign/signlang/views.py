from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from .models import Alphabet, Number, Word, MathExercise, ScienceLesson, LearningProgress, Video, InteractionLog
from .serializers import VideoSerializer
from rest_framework import status
from PIL import Image
from .inference import predict_letter

# Letters the Sign-MNIST model can recognise (A-Y, no J, no Z).
SUPPORTED_LETTERS = set("ABCDEFGHIKLMNOPQRSTUVWXY")

# Alphabet and Number interpretation
class AlphabetAPIView(APIView):
    def get(self, request, letter):
        try:
            alphabet = Alphabet.objects.get(letter=letter)
            return Response({
                'letter': alphabet.letter,
                'explanation': alphabet.explanation,
                'sign_language_image_url': alphabet.sign_language_image.url
            })
        except Alphabet.DoesNotExist:
            return Response({'error': 'Letter not found'}, status=404)

class NumberAPIView(APIView):
    def get(self, request, number):
        try:
            number_instance = Number.objects.get(number=number)
            return Response({
                'number': number_instance.number,
                'explanation': number_instance.explanation,
                'sign_language_image_url': number_instance.sign_language_image.url
            })
        except Number.DoesNotExist:
            return Response({'error': 'Number not found'}, status=404)

# Word and sentence conversion to sign language
class WordAPIView(APIView):
    def get(self, request, word):
        try:
            word_instance = Word.objects.get(gujarati_word=word)
            return Response({
                'gujarati_word': word_instance.gujarati_word,
                'explanation': word_instance.explanation,
                'sign_language_video_url': word_instance.sign_language_video.url
            })
        except Word.DoesNotExist:
            return Response({'error': 'Word not found'}, status=404)

# Mathematics exercises
class MathExerciseAPIView(APIView):
    def get(self, request):
        exercises = MathExercise.objects.all()
        exercise_data = [{'question': ex.question, 'explanation': ex.explanation} for ex in exercises]
        return Response({'exercises': exercise_data})

# Science lesson API
class ScienceLessonAPIView(APIView):
    def get(self, request):
        lessons = ScienceLesson.objects.all()
        lesson_data = [{'title': lesson.title, 'content': lesson.content} for lesson in lessons]
        return Response({'lessons': lesson_data})

# Learning Progress
class LearningProgressAPIView(APIView):
    def get(self, request, student_id):
        progress_records = LearningProgress.objects.filter(student__user_id=student_id)
        progress_data = [{'lesson_name': record.lesson_name, 'progress': record.progress} for record in progress_records]
        return Response({'progress': progress_data})

# Video Upload View
class VideoUploadView(APIView):
    def post(self, request, *args, **kwargs):
        serializer = VideoSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

# List and retrieve videos
class VideoListView(APIView):
    def get(self, request, *args, **kwargs):
        videos = Video.objects.all()
        serializer = VideoSerializer(videos, many=True)
        return Response(serializer.data)

# Retrieve a single video
class VideoDetailView(APIView):
    def get(self, request, pk, *args, **kwargs):
        try:
            video = Video.objects.get(pk=pk)
            serializer = VideoSerializer(video)
            return Response(serializer.data)
        except Video.DoesNotExist:
            return Response({'error': 'Video not found'}, status=404)


# --- Translation endpoints (used by the Flutter chat client) ---

class SignPredictAPIView(APIView):
    """POST an image of a hand sign -> predicted ASL letter + confidence."""
    def post(self, request):
        upload = request.FILES.get('image')
        if upload is None:
            return Response({'error': 'no image provided'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            image = Image.open(upload)
        except Exception:
            return Response({'error': 'invalid image'}, status=status.HTTP_400_BAD_REQUEST)
        letter, confidence = predict_letter(image)
        return Response({'prediction': letter, 'confidence': round(confidence, 4)})


class TextMessageAPIView(APIView):
    """POST {message} -> per-letter fingerspelling breakdown; logs the interaction."""
    def post(self, request):
        message = (request.data.get('message') or '').strip()
        if not message:
            return Response({'error': 'message is required'}, status=status.HTTP_400_BAD_REQUEST)
        fingerspelling = []
        for ch in message.upper():
            if ch.isalpha():
                supported = ch in SUPPORTED_LETTERS
                fingerspelling.append({
                    'char': ch,
                    'sign_image_url': f'/media/sign_language/alphabet/{ch}.png' if supported else None,
                    'unsupported': not supported,
                })
        body = {'message': message, 'fingerspelling': fingerspelling}
        InteractionLog.objects.create(message=message, response=body)
        return Response(body)
