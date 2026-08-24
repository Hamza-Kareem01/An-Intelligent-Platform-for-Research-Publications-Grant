from django.urls import path
from django.contrib.auth import views as auth_views
from .views import (
    submit_paper, campaign_list, campaign_detail, donate_to_campaign,
    publisher_verify_paper, agency_review_paper,
    publisher_reject_paper, agency_reject_paper,
    notifications_list, chat_view, my_campaigns,
    chatbot_response, release_funds,
    donation_receipt, campaign_funding_report,
)

urlpatterns = [
    path('submit/', submit_paper, name='submit_paper'),
    path('campaigns/', campaign_list, name='campaign_list'),
    path('my-campaigns/', my_campaigns, name='my_campaigns'),
    path('campaign/<int:id>/', campaign_detail, name='campaign_detail'),
    path('campaign/<int:pk>/donate/', donate_to_campaign, name='donate_to_campaign'),
    path('campaign/<int:pk>/publisher-verify/', publisher_verify_paper, name='publisher_verify'),
    path('campaign/<int:pk>/publisher-reject/', publisher_reject_paper, name='publisher_reject'),
    path('campaign/<int:pk>/agency-review/', agency_review_paper, name='agency_review'),
    path('campaign/<int:pk>/agency-reject/', agency_reject_paper, name='agency_reject'),
    path('campaign/<int:pk>/release-funds/', release_funds, name='release_funds'),
    path('campaign/<int:pk>/funding-report/', campaign_funding_report, name='campaign_funding_report'),
    path('campaign/<int:pk>/chat/<str:target_role>/', chat_view, name='chat_view'),
    path('notifications/', notifications_list, name='notifications'),
    path('api/chatbot/', chatbot_response, name='chatbot_response'),
    path('receipt/<int:donation_id>/', donation_receipt, name='donation_receipt'),
    # Custom styled login — overrides Django default within research app
    path('accounts/login/', auth_views.LoginView.as_view(
        template_name='registration/login.html'
    ), name='research_login'),
]
