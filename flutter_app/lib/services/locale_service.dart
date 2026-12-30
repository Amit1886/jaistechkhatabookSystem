import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import '../core/app_config.dart';

/// Flutter Universal Localization Service for JaisTech ERP / Billentra (Phase 13D-5).
/// Connects to backend:
/// - GET /settings/api/locale/config/
/// - GET /settings/api/locale/regional-profile/
/// - POST /settings/api/locale/preference/
class LocaleService extends ChangeNotifier {
  LocaleService({this.baseUrl = AppConfig.defaultBaseUrl}) {
    _initLocale();
  }

  final String baseUrl;
  final FlutterSecureStorage _storage = const FlutterSecureStorage();

  String _currentLanguage = 'en';
  Map<String, dynamic> _regionalProfile = {};
  Map<String, String> _translations = {};
  bool _isLoading = false;

  String get currentLanguage => _currentLanguage;
  Map<String, dynamic> get regionalProfile => _regionalProfile;
  bool get isLoading => _isLoading;
  bool get isRtl => _currentLanguage == 'ar';

  /// Standard Built-in Offline Fallback Catalog (Hindi & English)
  static final Map<String, Map<String, String>> _offlineCatalogs = {
    'en': {
      'login': 'Login',
      'email': 'Email',
      'password': 'Password',
      'dashboard': 'Dashboard',
      'settings': 'Settings',
      'invoices': 'Invoices',
      'payments': 'Payments',
      'total': 'Total',
      'save': 'Save',
      'cancel': 'Cancel',
      'error': 'An error occurred',
      'debit': 'Debit',
      'credit': 'Credit',
    },
    'hi': {
      'login': 'लॉगिन',
      'email': 'ईमेल',
      'password': 'पासवर्ड',
      'dashboard': 'डैशबोर्ड',
      'settings': 'सेटिंग्स',
      'invoices': 'बीजक (Invoices)',
      'payments': 'भुगतान',
      'total': 'कुल योग',
      'save': 'सहेजें',
      'cancel': 'रद्द करें',
      'error': 'त्रुटि हुई',
      'debit': 'नामे (Debit)',
      'credit': 'जमा (Credit)',
    },
    'mr': {
      'login': 'लॉगिन',
      'email': 'ईमेल',
      'password': 'पासवर्ड',
      'dashboard': 'डॅशबोर्ड',
      'settings': 'सेटिंग्ज',
      'invoices': 'बीजक (Invoices)',
      'payments': 'पेमेंट्स (देयके)',
      'total': 'एकूण',
      'save': 'जतन करा',
      'cancel': 'रद्द करा',
      'error': 'त्रुटी आढळली',
      'debit': 'नावे (Debit)',
      'credit': 'जमा (Credit)',
    },
    'gu': {
      'login': 'લૉગિન',
      'email': 'ઈમેઇલ',
      'password': 'પાસવર્ડ',
      'dashboard': 'ડેશબોર્ડ',
      'settings': 'સેટિંગ્સ',
      'invoices': 'ભરતિયું / બીલ (Invoices)',
      'payments': 'ચુકવણીઓ (Payments)',
      'total': 'કુલ',
      'save': 'સાચવો',
      'cancel': 'રદ કરો',
      'error': 'ભૂલ આવી',
      'debit': 'ઉધાર (Debit)',
      'credit': 'જમા (Credit)',
    },
  };

  Future<void> _initLocale() async {
    final saved = await _storage.read(key: 'user_language');
    if (saved != null && (saved == 'en' || saved == 'hi' || saved == 'mr' || saved == 'gu')) {
      _currentLanguage = saved;
    }
    _loadOfflineCatalog();
    await fetchRemoteLocaleConfig();
  }

  void _loadOfflineCatalog() {
    _translations = Map<String, String>.from(_offlineCatalogs[_currentLanguage] ?? _offlineCatalogs['en']!);
    notifyListeners();
  }

  /// Translate a given key with fallback to English then key itself
  String translate(String key) {
    if (_translations.containsKey(key)) {
      return _translations[key]!;
    }
    final enFallback = _offlineCatalogs['en']?[key];
    if (enFallback != null) {
      return enFallback;
    }
    return key;
  }

  /// Change active language and persist locally & on server if token present
  Future<void> setLanguage(String langCode) async {
    if (langCode != 'en' && langCode != 'hi' && langCode != 'mr' && langCode != 'gu') {
      // Guardrail: only allow catalog-ready languages
      return;
    }
    _currentLanguage = langCode;
    await _storage.write(key: 'user_language', value: langCode);
    _loadOfflineCatalog();

    // Push preference to backend API
    try {
      final token = await _storage.read(key: 'access_token');
      final headers = {
        'Content-Type': 'application/json',
        if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
      };
      await http.post(
        Uri.parse('$baseUrl/settings/api/locale/preference/'),
        headers: headers,
        body: jsonEncode({'language': langCode}),
      );
      await fetchRemoteLocaleConfig();
    } catch (_) {
      // Offline safe - local preference is already active
    }
    notifyListeners();
  }

  /// Fetches authoritative server configuration and regional profile
  Future<void> fetchRemoteLocaleConfig() async {
    try {
      final token = await _storage.read(key: 'access_token');
      final headers = {
        'Content-Type': 'application/json',
        'Accept-Language': _currentLanguage,
        if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
      };

      final profileRes = await http.get(
        Uri.parse('$baseUrl/settings/api/locale/regional-profile/?locale=${_currentLanguage}_IN'),
        headers: headers,
      );
      if (profileRes.statusCode == 200) {
        final data = jsonDecode(profileRes.body) as Map<String, dynamic>;
        _regionalProfile = Map<String, dynamic>.from(data['profile'] ?? {});
        notifyListeners();
      }
    } catch (_) {
      // Fallback to local default profile
    }
  }

  /// Mobile client formatting helpers
  String formatCurrency(num amount) {
    final sym = _regionalProfile['currency_symbol'] ?? '₹';
    return '$sym${amount.toStringAsFixed(2)}';
  }

  String formatNumber(num value) {
    return value.toStringAsFixed(2);
  }
}

