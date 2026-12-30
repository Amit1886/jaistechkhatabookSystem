from django.urls import path
from . import views

app_name = "smart_dashboard"

urlpatterns = [
    path("notifications/", views.notification_center, name="notification_center"),
    path("notifications/api/", views.notification_list_api, name="notification_list_api"),
    path("notifications/read/<int:notification_id>/", views.mark_notification_read, name="mark_notification_read"),
    path("notifications/mark-all-read/", views.mark_all_notifications_read, name="mark_all_notifications_read"),
    path("notifications/preferences/", views.notification_preferences, name="notification_preferences"),
    path("dashboard-data/", views.dashboard_data_api, name="dashboard_data_api"),
    path("weather/", views.weather_api, name="weather_api"),
    path("weather/refresh/", views.weather_refresh_api, name="weather_refresh_api"),
    path("widget/toggle/<str:widget_type>/", views.dashboard_widget_toggle, name="dashboard_widget_toggle"),
    path("holidays/", views.holiday_list, name="holiday_list"),
    path("calendar/", views.calendar_view, name="calendar_view"),
]
