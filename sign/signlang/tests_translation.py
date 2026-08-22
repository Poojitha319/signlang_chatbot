import io
from PIL import Image
from django.test import TestCase
from rest_framework.test import APIClient


def _fake_png():
    buf = io.BytesIO()
    Image.new('L', (200, 200), color=128).save(buf, format='PNG')
    buf.seek(0)
    return buf


class SignPredictTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_sign_predict_returns_letter_and_confidence(self):
        resp = self.client.post('/api/sign/', {'image': _fake_png()}, format='multipart')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertIn('prediction', body)
        self.assertIn('confidence', body)
        self.assertEqual(len(body['prediction']), 1)          # single letter
        self.assertTrue(0.0 <= body['confidence'] <= 1.0)

    def test_sign_predict_missing_image_is_400(self):
        resp = self.client.post('/api/sign/', {}, format='multipart')
        self.assertEqual(resp.status_code, 400)


class TextMessageTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_text_message_returns_fingerspelling(self):
        resp = self.client.post('/api/text_messages/', {'message': 'Hi J'}, format='json')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['message'], 'Hi J')
        chars = [t['char'] for t in body['fingerspelling']]
        self.assertEqual(chars, ['H', 'I', 'J'])              # space skipped
        self.assertTrue(body['fingerspelling'][2]['unsupported'])  # J has no static sign

    def test_text_message_is_logged(self):
        from signlang.models import InteractionLog
        self.client.post('/api/text_messages/', {'message': 'AB'}, format='json')
        self.assertEqual(InteractionLog.objects.filter(message='AB').count(), 1)

    def test_text_message_empty_is_400(self):
        resp = self.client.post('/api/text_messages/', {'message': ''}, format='json')
        self.assertEqual(resp.status_code, 400)
