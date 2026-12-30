from django.apps import AppConfig

class CoreSettingsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core_settings'

    def ready(self):
        # Ensure all registered Indian and international languages exist in django.conf.locale.LANG_INFO
        # so Django admin, get_language_info(), formatters and serializers never crash on regional languages.
        from django.conf import locale
        # Dictionary of language metadata for any languages not native to standard Django LANG_INFO
        CUSTOM_LANG_INFO = {
            'gu': {'bidi': False, 'code': 'gu', 'name': 'Gujarati', 'name_local': 'ગુજરાતી'},
            'mr': {'bidi': False, 'code': 'mr', 'name': 'Marathi', 'name_local': 'मराठी'},
            'pa': {'bidi': False, 'code': 'pa', 'name': 'Punjabi', 'name_local': 'ਪੰਜਾਬી'},
            'ta': {'bidi': False, 'code': 'ta', 'name': 'Tamil', 'name_local': 'தமிழ்'},
            'te': {'bidi': False, 'code': 'te', 'name': 'Telugu', 'name_local': 'తెలుగు'},
            'kn': {'bidi': False, 'code': 'kn', 'name': 'Kannada', 'name_local': 'ಕನ್ನಡ'},
            'ml': {'bidi': False, 'code': 'ml', 'name': 'Malayalam', 'name_local': 'മലയാളം'},
            'or': {'bidi': False, 'code': 'or', 'name': 'Odia', 'name_local': 'ଓଡ଼ିଆ'},
            'as': {'bidi': False, 'code': 'as', 'name': 'Assamese', 'name_local': 'অসমীয়া'},
            'ur': {'bidi': True, 'code': 'ur', 'name': 'Urdu', 'name_local': 'اردو'},
        }
        for code, info in CUSTOM_LANG_INFO.items():
            if code not in locale.LANG_INFO:
                locale.LANG_INFO[code] = info
