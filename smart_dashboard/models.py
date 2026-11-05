from django.conf import settings
from django.db import models


class NotificationTemplate(models.Model):
    TEMPLATE_TYPE_CHOICES = [
        ("due_reminder", "Due Reminder"),
        ("payment_followup", "Payment Follow-up"),
        ("order_confirmation", "Order Confirmation"),
        ("welcome", "Welcome"),
        ("festival_greeting", "Festival Greeting"),
        ("subscription_expiry", "Subscription Expiry"),
        ("low_stock_alert", "Low Stock Alert"),
        ("custom", "Custom"),
    ]

    CHANNEL_CHOICES = [
        ("in_app", "In-App"),
        ("browser", "Browser Push"),
        ("sms", "SMS"),
        ("whatsapp", "WhatsApp"),
        ("email", "Email"),
        ("rcs", "RCS"),
    ]

    name = models.CharField(max_length=100, help_text="Human-readable template name")
    template_type = models.CharField(max_length=40, choices=TEMPLATE_TYPE_CHOICES)
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES)
    subject = models.CharField(max_length=200, blank=True, help_text="Email subject or notification title template")
    body_template = models.TextField(help_text="Template body with {{ variable }} placeholders")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_notification_templates",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Notification Template"
        verbose_name_plural = "Notification Templates"
        indexes = [
            models.Index(fields=["template_type", "channel", "is_active"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["template_type", "channel"],
                name="unique_template_per_type_channel",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_template_type_display()} / {self.get_channel_display()})"


class UserNotificationPreference(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preference",
    )
    email_notifications = models.BooleanField(default=True)
    sms_notifications = models.BooleanField(default=False)
    whatsapp_notifications = models.BooleanField(default=True)
    browser_notifications = models.BooleanField(default=True)
    in_app_notifications = models.BooleanField(default=True)
    rcs_notifications = models.BooleanField(default=False)
    quiet_hours_start = models.TimeField(null=True, blank=True, help_text="Start of quiet hours (HH:MM)")
    quiet_hours_end = models.TimeField(null=True, blank=True, help_text="End of quiet hours (HH:MM)")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "User Notification Preference"
        verbose_name_plural = "User Notification Preferences"

    def __str__(self):
        return f"Preferences for {self.user}"

    def is_in_quiet_hours(self, check_time=None):
        from django.utils import timezone

        if not (self.quiet_hours_start and self.quiet_hours_end):
            return False
        check_time = check_time or timezone.now().time()
        start = self.quiet_hours_start
        end = self.quiet_hours_end
        if start <= end:
            return start <= check_time <= end
        else:
            return check_time >= start or check_time <= end


class DeliveryLog(models.Model):
    CHANNEL_CHOICES = [
        ("in_app", "In-App"),
        ("browser", "Browser Push"),
        ("sms", "SMS"),
        ("whatsapp", "WhatsApp"),
        ("email", "Email"),
        ("rcs", "RCS"),
    ]

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("sent", "Sent"),
        ("delivered", "Delivered"),
        ("failed", "Failed"),
        ("skipped", "Skipped"),
        ("queued", "Queued"),
    ]

    notification = models.ForeignKey(
        "notifications.Notification",
        on_delete=models.CASCADE,
        related_name="delivery_logs",
    )
    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    provider = models.CharField(max_length=50, blank=True, help_text="Provider used (e.g., fast2sms, meta_cloud_api)")
    external_id = models.CharField(max_length=200, blank=True, help_text="Provider response / message ID")
    sent_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    failure_reason = models.TextField(blank=True)
    retry_count = models.PositiveSmallIntegerField(default=0)
    scheduled_for = models.DateTimeField(null=True, blank=True, help_text="When delivery should occur")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["notification", "channel", "status"]),
            models.Index(fields=["status", "scheduled_for"]),
            models.Index(fields=["created_at"]),
        ]
        verbose_name = "Delivery Log"
        verbose_name_plural = "Delivery Logs"

    def __str__(self):
        return f"{self.notification_id} - {self.get_channel_display()} - {self.get_status_display()}"


class NotificationAudit(models.Model):
    notification = models.ForeignKey(
        "notifications.Notification",
        on_delete=models.CASCADE,
        related_name="audit_entries",
    )
    action = models.CharField(
        max_length=30,
        choices=[
            ("created", "Created"),
            ("dispatched", "Dispatched"),
            ("delivered", "Delivered"),
            ("failed", "Failed"),
            ("read", "Read"),
            ("dismissed", "Dismissed"),
            ("deleted", "Deleted"),
        ],
    )
    channel = models.CharField(max_length=20, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notification_audit_entries",
    )
    detail = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["notification", "action"]),
            models.Index(fields=["timestamp"]),
        ]
        verbose_name = "Notification Audit Entry"
        verbose_name_plural = "Notification Audit Entries"

    def __str__(self):
        return f"{self.notification_id} - {self.action} at {self.timestamp}"


class Holiday(models.Model):
    HOLIDAY_TYPE_CHOICES = [
        ("national", "National Holiday"),
        ("state", "State Holiday"),
        ("company", "Company Holiday"),
        ("branch", "Branch Holiday"),
    ]

    name = models.CharField(max_length=100)
    date = models.DateField(db_index=True)
    description = models.TextField(blank=True)
    holiday_type = models.CharField(
        max_length=20,
        choices=HOLIDAY_TYPE_CHOICES,
        default="national",
        help_text="Type of holiday: national, state, company, or branch",
    )
    is_national = models.BooleanField(default=False, help_text="National holiday (applies to all companies)")
    is_active = models.BooleanField(default=True, help_text="Show on calendar")
    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="holidays",
        help_text="Leave blank for company-agnostic national holidays",
    )
    branch = models.ForeignKey(
        "retail_os.Branch",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="holidays",
        help_text="Leave blank for non-branch-specific holidays",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date"]
        verbose_name = "Holiday"
        verbose_name_plural = "Holidays"
        constraints = [
            models.UniqueConstraint(
                fields=["date", "company"],
                name="unique_holiday_per_company",
            ),
        ]

    def __str__(self):
        return f"{self.name} - {self.date}"

    def get_type_badge_class(self):
        return {
            "national": "smart-badge high-due-score good",
            "state": "smart-badge high-due-score watch",
            "company": "smart-badge high-due-score warn",
            "branch": "smart-badge high-due-score risk",
        }.get(self.holiday_type, "smart-badge")


class CalendarEvent(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="calendar_events",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    start_datetime = models.DateTimeField()
    end_datetime = models.DateTimeField()
    location = models.CharField(max_length=200, blank=True)
    is_all_day = models.BooleanField(default=False)
    is_reminder = models.BooleanField(default=False, help_text="Show on dashboard as a reminder")
    reminder_minutes = models.PositiveSmallIntegerField(
        default=30,
        help_text="Minutes before event to remind (for reminder events only)",
    )
    color = models.CharField(max_length=7, default="#0f766e", help_text="Hex color for the calendar event")
    related_party = models.ForeignKey(
        "khataapp.Party",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="calendar_events",
    )
    related_invoice = models.ForeignKey(
        "commerce.Invoice",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="calendar_events",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_datetime"]
        verbose_name = "Calendar Event"
        verbose_name_plural = "Calendar Events"
        indexes = [
            models.Index(fields=["user", "start_datetime"]),
            models.Index(fields=["is_reminder", "start_datetime"]),
        ]

    def __str__(self):
        return f"{self.title} - {self.start_datetime}"


class SmartDashboardWidget(models.Model):
    WIDGET_TYPE_CHOICES = [
        ("notifications", "Notifications Bell"),
        ("holiday", "Upcoming Holiday"),
        ("calendar", "Upcoming Calendar Events"),
        ("announcement", "Announcement Banner"),
        ("weather", "Weather"),
        ("festival", "Festival Campaign"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="dashboard_widgets",
    )
    widget_type = models.CharField(max_length=30, choices=WIDGET_TYPE_CHOICES)
    is_enabled = models.BooleanField(default=True)
    position = models.PositiveSmallIntegerField(default=0, help_text="Display order on dashboard")
    config = models.JSONField(default=dict, blank=True, help_text="Widget-specific configuration")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position"]
        verbose_name = "Smart Dashboard Widget"
        verbose_name_plural = "Smart Dashboard Widgets"
        indexes = [
            models.Index(fields=["user", "is_enabled", "position"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "widget_type"],
                name="unique_widget_per_user_type",
            ),
        ]

    def __str__(self):
        return f"{self.get_widget_type_display()} for {self.user}"


class Festival(models.Model):
    FESTIVAL_TYPE_CHOICES = [
        ("religious", "Religious"),
        ("national", "National"),
        ("cultural", "Cultural"),
        ("seasonal", "Seasonal"),
        ("regional", "Regional"),
        ("custom", "Custom"),
    ]

    ICON_CATEGORY_CHOICES = [
        ("default", "Default"),
        ("diwali", "Diwali"),
        ("holi", "Holi"),
        ("durga_puja", "Durga Puja"),
        ("ganesh_chaturthi", "Ganesh Chaturthi"),
        ("navratri", "Navratri"),
        ("ramadan", "Ramadan"),
        ("christmas", "Christmas"),
        ("eid", "Eid"),
        ("guru_purab", "Guru Purab"),
        ("guru_nanak_jayanti", "Guru Nanak Jayanti"),
        ("mahashivratri", "Mahashivratri"),
        ("hanuman_jayanti", "Hanuman Jayanti"),
        ("krishna_janmashtami", "Krishna Janmashtami"),
        ("raksha_bandhan", "Raksha Bandhan"),
        ("pongal", "Pongal"),
        ("onam", "Onam"),
        ("vishu", "Vishu"),
        ("baisakhi", "Baisakhi"),
        ("govardhan_puja", "Govardhan Puja"),
        ("bhai_dooj", "Bhai Dooj"),
        ("chhath", "Chhath"),
        ("other", "Other"),
    ]

    name = models.CharField(max_length=120, help_text="Festival name")
    date = models.DateField(db_index=True, help_text="Date of the festival")
    festival_type = models.CharField(
        max_length=20,
        choices=FESTIVAL_TYPE_CHOICES,
        default="cultural",
        help_text="Category of the festival",
    )
    description = models.TextField(blank=True, help_text="Optional description or significance")
    icon_category = models.CharField(
        max_length=40,
        choices=ICON_CATEGORY_CHOICES,
        default="default",
        help_text="Icon/theme category for display",
    )
    is_active = models.BooleanField(default=True, help_text="Show on calendar")
    company = models.ForeignKey(
        "core_settings.CompanySettings",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="festivals",
        help_text="Leave blank for all-company festivals",
    )
    branch = models.ForeignKey(
        "retail_os.Branch",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="festivals",
        help_text="Leave blank for non-branch-specific festivals",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date"]
        verbose_name = "Festival"
        verbose_name_plural = "Festivals"
        indexes = [
            models.Index(fields=["date", "is_active"]),
        ]

    def __str__(self):
        return f"{self.name} - {self.date}"

    def get_icon_class(self):
        icon_map = {
            "diwali": "bi bi-stars",
            "holi": "bi bi-brush",
            "durga_puja": "bi bi-gem",
            "ganesh_chaturthi": "bi bi-emoji-smile",
            "navratri": "bi bi-music",
            "ramadan": "bi bi-moon",
            "christmas": "bi bi-tree",
            "eid": "bi bi-gift",
            "guru_purab": "bi bi-torch",
            "guru_nanak_jayanti": "bi bi-torch",
            "mahashivratri": "bi bi-drum",
            "hanuman_jayanti": "bi bi-shield-check",
            "krishna_janmashtami": "bi bi-music",
            "raksha_bandhan": "bi bi-link",
            "pongal": "bi bi-sun",
            "onam": "bi bi-flower",
            "vishu": "bi bi-flower",
            "baisakhi": "bi bi-award",
            "govardhan_puja": "bi bi-box",
            "bhai_dooj": "bi bi-heart",
            "chhath": "bi bi-sun",
        }
        return icon_map.get(self.icon_category, "bi bi-star")

    def get_type_badge_class(self):
        return {
            "religious": "smart-badge high-due-score good",
            "national": "smart-badge high-due-score watch",
            "cultural": "smart-badge high-due-score warn",
            "seasonal": "smart-badge high-due-score info",
            "regional": "smart-badge high-due-score risk",
            "custom": "smart-badge high-due-score",
        }.get(self.festival_type, "smart-badge")
