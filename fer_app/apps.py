from django.apps import AppConfig


class FerAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'fer_app'
    verbose_name = 'FER Confidence Analysis'
    fer_model = None
    
    def ready(self):
        """App ready - model will be loaded on first use"""
        pass
    
    def get_fer_model(self):
        """Lazy load the FER model only when needed"""
        if self.fer_model is None:
            from .ml.model_inference import FERModel
            print("⏳ Loading DeepFace model (first time only)...")
            self.fer_model = FERModel()
            try:
                self.fer_model.load()
                print("✓ DeepFace emotion recognition model loaded successfully")
            except Exception as e:
                print(f"⚠ Model initialization warning: {e}")
                print("  Note: DeepFace will download models on first use")
        return self.fer_model
