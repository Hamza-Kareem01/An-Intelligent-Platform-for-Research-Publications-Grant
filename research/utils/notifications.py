"""
Notification utility functions for the Research Grant Platform.
Creates in-app notifications for key events.
"""

from research.models import Notification


def create_notification(user, title, message, notification_type='general', link=None):
    """
    Create an in-app notification for a user.
    
    Args:
        user: The CustomUser to notify.
        title: Short notification title.
        message: Detailed notification message.
        notification_type: One of 'paper_submission', 'verification', 'approval', 'donation', 'general'.
        link: Optional URL to link to from the notification.
    """
    try:
        Notification.objects.create(
            user=user,
            title=title,
            message=message,
            notification_type=notification_type,
            link=link
        )
    except Exception as e:
        print(f"Notification Error: {e}")
