"""
API URL configuration for FER app
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView
from .api_views import UserViewSet, AnalysisViewSet, analyze_image_api, analyze_video_api

# Create router for viewsets
router = DefaultRouter()
router.register(r'users', UserViewSet, basename='user')
router.register(r'analyses', AnalysisViewSet, basename='analysis')

urlpatterns = [
    # JWT Authentication
    path('auth/login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/verify/', TokenVerifyView.as_view(), name='token_verify'),
    
    # Analysis endpoints
    path('analyze/image/', analyze_image_api, name='analyze_image_api'),
    path('analyze/video/', analyze_video_api, name='analyze_video_api'),
    
    # Router URLs (CRUD)
    path('', include(router.urls)),
]
