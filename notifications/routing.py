from __future__ import annotations

import logging

from notifications.models import DeliveryLog, Notification

logger = logging.getLogger(__name__)


class BaseChannel:
    """Base interface for a notification delivery channel.

    External providers (SMS / WhatsApp / email) are NOT implemented yet.
    Subclasses implement ``send`` to actually push the notification.
    """

    name = "base"

    def send(self, notification: Notification) -> DeliveryLog:
        """Create and return a DeliveryLog entry for this channel."""
        log = DeliveryLog.objects.create(
            notification=notification,
            channel=self.name,
            status=DeliveryLog.Status.PENDING,
        )
        # No external provider is wired up yet; mark as pending.
        log.status = DeliveryLog.Status.PENDING
        log.save(update_fields=["status"])
        return log


class InAppChannel(BaseChannel):
    name = DeliveryLog.Channel.IN_APP

    def send(self, notification: Notification) -> DeliveryLog:
        log = DeliveryLog.objects.create(
            notification=notification,
            channel=self.name,
            status=DeliveryLog.Status.SENT,
        )
        return log


class ChannelRouter:
    """Routes a notification to the configured channels.

    Channels are pluggable. Business modules never import a channel
    directly; they call ``notification_service.send(...)``.
    """

    DEFAULT_CHANNELS = [DeliveryLog.Channel.IN_APP]

    def __init__(self, channels: list[BaseChannel] | None = None):
        self._channels = channels or self._default_channels()

    def _default_channels(self) -> list[BaseChannel]:
        return [InAppChannel()]

    def register(self, channel: BaseChannel) -> None:
        self._channels.append(channel)

    def route(self, notification: Notification, channels: list[str] | None = None) -> list[DeliveryLog]:
        """Deliver ``notification`` to each selected channel.

        Returns the list of created ``DeliveryLog`` entries.
        """
        if channels is None:
            channels = [c.name for c in self._channels]

        logs: list[DeliveryLog] = []
        for channel_name in channels:
            channel = self._get_channel(channel_name)
            if channel is None:
                logger.warning("No channel registered for %r", channel_name)
                continue
            try:
                log = channel.send(notification)
                logs.append(log)
            except Exception as exc:  # pragma: no cover - defensive
                logger.exception("Channel %r failed: %s", channel_name, exc)
                DeliveryLog.objects.create(
                    notification=notification,
                    channel=channel_name,
                    status=DeliveryLog.Status.FAILED,
                    error=str(exc),
                )
        return logs

    def _get_channel(self, name: str) -> BaseChannel | None:
        for channel in self._channels:
            if channel.name == name:
                return channel
        return None