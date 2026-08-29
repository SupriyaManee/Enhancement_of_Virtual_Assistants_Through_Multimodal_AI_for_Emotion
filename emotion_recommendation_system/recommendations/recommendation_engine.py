from .models import RecommendationItem, UserRecommendation
from facial_emotion.models import FacialEmotionCapture
from voice_emotion.models import VoiceEmotionAnalysis
from django.db.models import Q, Count, Avg
from datetime import timedelta
from django.utils import timezone
import random

class RecommendationEngine:
    def __init__(self, user):
        self.user = user
    
    def get_recent_emotions(self, days=7):
        """Get user's recent emotional state"""
        since = timezone.now() - timedelta(days=days)
        
        # Get facial emotions
        facial_emotions = list(FacialEmotionCapture.objects.filter(
            user=self.user,
            captured_at__gte=since
        ).values_list('detected_emotion', flat=True))
        
        # Get voice emotions
        voice_emotions = list(VoiceEmotionAnalysis.objects.filter(
            user=self.user,
            analyzed_at__gte=since
        ).values_list('detected_emotion', flat=True))
        
        all_emotions = facial_emotions + voice_emotions
        
        if not all_emotions:
            return ['neutral']
        
        # Get most common emotions
        emotion_counts = {}
        for emotion in all_emotions:
            emotion_counts[emotion] = emotion_counts.get(emotion, 0) + 1
        
        # Sort by frequency
        sorted_emotions = sorted(emotion_counts.items(), key=lambda x: x[1], reverse=True)
        return [emotion for emotion, _ in sorted_emotions[:3]]
    
    def get_recommendations(self, emotion=None, limit=10):
        """Get personalized recommendations"""
        if emotion is None:
            # Use recent emotional patterns
            recent_emotions = self.get_recent_emotions()
            primary_emotion = recent_emotions[0] if recent_emotions else 'neutral'
        else:
            primary_emotion = emotion
            recent_emotions = [emotion]
        
        # Find items matching emotions
        recommendations = RecommendationItem.objects.filter(
            is_active=True
        ).filter(
            Q(target_emotions__contains=[primary_emotion]) |
            Q(target_emotions__overlap=recent_emotions)
        ).order_by('-popularity_score')[:limit * 2]
        
        # Calculate relevance scores
        scored_items = []
        for item in recommendations:
            relevance = self._calculate_relevance(item, primary_emotion, recent_emotions)
            scored_items.append((item, relevance))
        
        # Sort by relevance
        scored_items.sort(key=lambda x: x[1], reverse=True)
        
        # Return top items
        final_recommendations = []
        for item, relevance in scored_items[:limit]:
            # Create recommendation record
            rec = UserRecommendation.objects.create(
                user=self.user,
                item=item,
                emotion_context=primary_emotion,
                relevance_score=relevance
            )
            final_recommendations.append(rec)
        
        return final_recommendations
    
    def _calculate_relevance(self, item, primary_emotion, recent_emotions):
        """Calculate relevance score for recommendation"""
        score = 0.0
        
        # Emotion match
        if primary_emotion in item.target_emotions:
            score += 50
        
        for emotion in recent_emotions:
            if emotion in item.target_emotions:
                score += 20
        
        # Popularity
        score += item.popularity_score * 2
        
        # User preferences (if any)
        profile = self.user.profile
        if profile.preferred_categories:
            if item.category in profile.preferred_categories:
                score += 30
        
        # Randomness for diversity
        score += random.uniform(0, 10)
        
        return round(score, 2)
