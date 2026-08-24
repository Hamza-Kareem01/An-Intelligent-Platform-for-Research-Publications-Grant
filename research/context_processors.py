"""
Context processor to inject unread notification count into all templates.
"""


def notification_count(request):
    """Add unread notification and message count to template context for all pages."""
    if request.user.is_authenticated:
        unread_notifs = request.user.notifications.filter(is_read=False).count()
        unread_msgs = 0
        if hasattr(request.user, 'received_messages'):
            unread_msgs = request.user.received_messages.filter(is_read=False).count()
        return {'unread_notification_count': unread_notifs + unread_msgs}
    return {'unread_notification_count': 0}
