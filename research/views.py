from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.http import HttpResponse, JsonResponse
from django.contrib.auth.decorators import login_required
import json
from django.contrib import messages
from django.db.models import Sum, Count, Q
from django.core.mail import send_mail
from django.conf import settings
from decimal import Decimal

from .forms import ResearchPaperForm, RejectionForm
from .models import ResearchPaper, Notification, Message

# 🤖 AI import (Groq LLM-based)
try:
    from .utils.ai_utils import generate_ai_summary, extract_keywords
except ImportError:
    generate_ai_summary = None
    extract_keywords = None

# 🔔 Notification utility
try:
    from .utils.notifications import create_notification
except ImportError:
    create_notification = None

# 🕵️ NLP Similarity Detection
try:
    from .utils.similarity import detect_suspicious_submission
except ImportError:
    detect_suspicious_submission = None


# =========================
# STATIC PAGES
# =========================
def landing_page(request):
    return render(request, 'research/landing_page.html')

def about_page(request):
    return render(request, 'research/about_page.html')


# =========================
# SUBMIT PAPER
# =========================
@login_required
def submit_paper(request):
    # Only researchers can submit papers
    if request.user.role != 'researcher':
        role_display = request.user.get_role_display()
        messages.error(
            request,
            f"Access denied. Only Researchers can submit papers. "
            f"Your current role is '{role_display}'."
        )
        return redirect('campaign_list')

    if request.method == 'POST':
        form = ResearchPaperForm(request.POST, request.FILES)

        if form.is_valid():
            paper = form.save(commit=False)
            paper.researcher = request.user

            # 🤖 AI PROCESSING (Groq Llama 3.3)
            if paper.abstract:
                try:
                    if generate_ai_summary:
                        paper.ai_summary = generate_ai_summary(paper.abstract)
                    else:
                        paper.ai_summary = paper.abstract[:200]

                    if extract_keywords:
                        keywords_list = extract_keywords(paper.abstract + " " + paper.title)
                        paper.keywords = ", ".join(keywords_list) if keywords_list else ""
                    else:
                        paper.keywords = ""
                except Exception as e:
                    print(f"AI Processing Error: {e}")
                    paper.ai_summary = paper.abstract[:200]
                    paper.keywords = ""

            # 🕵️ SIMILARITY DETECTION
            if detect_suspicious_submission:
                try:
                    # Get all existing papers excluding the current one (if it were saved)
                    # We can use all papers since it's a new submission
                    existing_papers = ResearchPaper.objects.all()
                    
                    pdf_file = request.FILES.get('pdf')
                    max_sim, best_match, is_suspicious = detect_suspicious_submission(
                        paper, existing_papers, pdf_file
                    )
                    
                    paper.similarity_score = max_sim
                    paper.is_suspicious = is_suspicious
                    if best_match:
                        paper.similar_paper = best_match
                        
                    if is_suspicious:
                        messages.warning(
                            request, 
                            f"Note: Your submission was flagged for high similarity ({max_sim:.1f}%) with an existing paper. "
                            "It will be reviewed manually."
                        )
                except Exception as e:
                    print(f"Similarity check error in view: {e}")

            paper.save()

            # 🔔 IN-APP NOTIFICATION: Paper submitted
            if create_notification:
                paper_link = f"/research/campaign/{paper.pk}/"
                create_notification(
                    user=request.user,
                    title="Paper Submitted Successfully",
                    message=f"Your paper '{paper.title}' has been submitted and is awaiting verification.",
                    notification_type='paper_submission',
                    link=paper_link
                )

            # 📧 SUPERVISOR EMAIL NOTIFICATION
            if paper.supervisor_email:
                try:
                    subject = f"Research Paper Submission - Needs Your Signature: {paper.title}"
                    message = f"""Dear Supervisor,

A researcher has submitted a paper titled "{paper.title}" and requested your signature/verification.

Paper Details:
- Title: {paper.title}
- Category: {paper.get_category_display()}
- Abstract: {paper.abstract[:300]}...
- Researcher: {request.user.username}
- Funding Required: ${paper.funding_required}
- Duration: {paper.duration_months} months

Please review and provide your signature in the system.

Link: http://127.0.0.1:8000/research/campaign/{paper.pk}/

Regards,
Research Grant Platform"""

                    send_mail(
                        subject,
                        message,
                        settings.DEFAULT_FROM_EMAIL,
                        [paper.supervisor_email],
                        fail_silently=False,
                    )
                    messages.success(
                        request,
                        f"Paper submitted successfully! Notification sent to supervisor: {paper.supervisor_email}"
                    )
                except Exception as e:
                    print("Email Error:", e)
                    messages.success(
                        request,
                        "Paper submitted successfully! However, supervisor notification could not be sent."
                    )
            else:
                messages.success(request, "Paper submitted successfully! It will appear after admin verification.")

            return redirect('campaign_list')
    else:
        form = ResearchPaperForm()

    return render(request, 'submit_paper.html', {'form': form})


# =========================
# CAMPAIGN LIST (Dynamic Stats + Search)
# =========================
def campaign_list(request):
    # ── Role-based Visibility ──────────────────────────────
    if request.user.is_authenticated:
        if request.user.role == 'publisher':
            all_visible = ResearchPaper.objects.filter(
                Q(is_verified=True, agency_approved=True, is_public=True)
                | Q(publisher_verified=False, publisher_rejected=False)
            )
        elif request.user.role == 'funding_agency':
            all_visible = ResearchPaper.objects.filter(
                Q(is_verified=True, agency_approved=True, is_public=True)
                | Q(publisher_verified=True, agency_approved=False, agency_rejected=False)
            )
        elif request.user.role == 'researcher':
            all_visible = ResearchPaper.objects.filter(
                Q(is_verified=True, agency_approved=True, is_public=True)
                | Q(researcher=request.user)
            )
        else:
            # Donors see only fully public/approved campaigns
            all_visible = ResearchPaper.objects.filter(
                is_verified=True, agency_approved=True, is_public=True
            )
    else:
        # Guests see only public campaigns
        all_visible = ResearchPaper.objects.filter(
            is_verified=True, agency_approved=True, is_public=True
        )

    # ── Search ──────────────────────────────────────────────
    query = request.GET.get('q', '').strip()

    if query:
        all_matching = all_visible.filter(
            Q(title__icontains=query) |
            Q(abstract__icontains=query) |
            Q(keywords__icontains=query) |
            Q(category__icontains=query)
        ).order_by('-created_at')
    else:
        all_matching = all_visible.order_by('-created_at')

    # ── Split into Active vs Completed vs Pending ─────────────────────
    active_campaigns = []
    completed_campaigns = []
    pending_campaigns = []

    for paper in all_matching:
        is_fully_funded = (paper.funding_required and paper.funding_required > 0 and paper.total_donated >= paper.funding_required)
        is_completed = paper.is_fund_released or is_fully_funded
        
        is_active = (
            paper.agency_approved and 
            paper.is_public and 
            not paper.publisher_rejected and 
            not paper.agency_rejected and 
            not paper.is_fund_released and 
            not is_fully_funded
        )

        if paper.is_rejected:
            continue  # Rejected must not appear in active/pending list
        elif is_completed:
            completed_campaigns.append(paper)
        elif is_active:
            active_campaigns.append(paper)
        else:
            pending_campaigns.append(paper)

    # ── Dynamic Platform Stats ─────────────────────────────
    public_papers = ResearchPaper.objects.filter(is_public=True)
    total_funding_result = public_papers.aggregate(total=Sum('total_donated'))
    total_funding = total_funding_result['total'] or Decimal('0')

    total_active = len(active_campaigns)
    total_completed = len(completed_campaigns)

    if public_papers.count() > 0:
        fully_funded_count = sum(
            1 for p in public_papers
            if p.funding_required and p.total_donated >= p.funding_required
        )
        success_rate = round((fully_funded_count / public_papers.count()) * 100, 1)
    else:
        success_rate = 0.0

    try:
        from funding.models import Donation
        total_donors = Donation.objects.values('donor').distinct().count()
    except Exception:
        total_donors = 0

    return render(request, 'campaign_list.html', {
        'campaigns': active_campaigns,           # backward-compat name — active only
        'completed_campaigns': completed_campaigns,
        'pending_campaigns': pending_campaigns,
        'query': query,
        'total_funding': total_funding,
        'total_campaigns': total_active,
        'total_completed': total_completed,
        'success_rate': success_rate,
        'total_donors': total_donors,
    })


# =========================
# CAMPAIGN DETAIL
# =========================
def campaign_detail(request, id):
    campaign = get_object_or_404(ResearchPaper, id=id)

    # ── Visibility Check ──────────────────────────────────────
    if not campaign.is_public:
        allowed = False
        if request.user.is_authenticated:
            if request.user == campaign.researcher:
                allowed = True
            elif request.user.role == 'publisher':
                allowed = True
            elif request.user.role == 'funding_agency' and campaign.publisher_verified:
                allowed = True
        
        if not allowed:
            messages.error(request, "This campaign is not public yet.")
            return redirect('campaign_list')

    # ── Progress ─────────────────────────────────────────────
    if campaign.funding_required and campaign.funding_required > 0:
        progress = float((campaign.total_donated / campaign.funding_required) * 100)
        progress = max(0.0, min(100.0, progress))
    else:
        progress = 0.0

    # ── Keywords ─────────────────────────────────────────────
    keywords = [k.strip() for k in campaign.keywords.split(',')] if campaign.keywords else []

    # ── Days Left ────────────────────────────────────────────
    if campaign.created_at:
        days_passed = (timezone.now().date() - campaign.created_at.date()).days
        days_left = max(0, campaign.duration_months * 30 - days_passed)
    else:
        days_left = campaign.duration_months * 30

    # ── Real Donations ───────────────────────────────────────
    recent_donations = campaign.donations.select_related('donor').all()[:5]

    return render(request, 'campaign_detail.html', {
        'campaign': campaign,
        'progress': progress,
        'supporters_count': campaign.supporters_count,
        'days_left': days_left,
        'keywords': keywords,
        'recent_donations': recent_donations,
    })


# =========================
# DONATE TO CAMPAIGN
# =========================
@login_required
def donate_to_campaign(request, pk):
    paper = get_object_or_404(ResearchPaper, pk=pk)

    # ── Safety checks: block donations to ineligible papers ──────────────
    if paper.is_rejected:
        messages.error(request, "This research paper has been rejected and cannot accept donations.")
        return redirect('campaign_detail', id=paper.pk)

    if not paper.agency_approved:
        messages.error(request, "This paper has not been approved by a Funding Agency yet. Donations are not open.")
        return redirect('campaign_detail', id=paper.pk)

    if not paper.is_public:
        messages.error(request, "This campaign is not publicly open for donations.")
        return redirect('campaign_detail', id=paper.pk)

    # Block donations to fully funded campaigns
    if paper.funding_required and paper.total_donated >= paper.funding_required:
        messages.error(request, "This campaign has already reached its funding goal and is no longer accepting donations.")
        return redirect('campaign_detail', id=paper.pk)

    # Block donations to campaigns where funds are already released
    if paper.is_fund_released:
        messages.error(request, "Funds for this campaign have already been released. Donations are closed.")
        return redirect('campaign_detail', id=paper.pk)

    # Prevent researcher from donating to their own paper
    if request.user == paper.researcher:
        messages.error(request, "You cannot donate to your own research paper.")
        return redirect('campaign_detail', id=paper.pk)

    if request.method == 'POST':
        import uuid
        from funding.forms import DonationForm
        form = DonationForm(request.POST)

        if form.is_valid():
            donation = form.save(commit=False)
            donation.donor = request.user
            donation.research_paper = paper
            
            # Simulated Payment Logic
            donation.transaction_id = f"TXN-{uuid.uuid4().hex[:8].upper()}"
            donation.payment_status = 'completed'
            
            donation.save()

            # Update paper stats
            paper.total_donated += donation.amount
            paper.current_funding += donation.amount
            paper.supporters_count += 1
            paper.save(update_fields=['total_donated', 'current_funding', 'supporters_count'])

            # 🔔 IN-APP NOTIFICATION: Donation received
            if create_notification:
                paper_link = f"/research/campaign/{paper.pk}/"
                create_notification(
                    user=paper.researcher,
                    title="New Donation Received! 💰",
                    message=f"{request.user.username} donated ${donation.amount:.2f} to your paper '{paper.title}'.",
                    notification_type='donation',
                    link=paper_link
                )

            # Render payment success page instead of redirecting
            return render(request, 'research/payment_success.html', {
                'donation': donation,
                'paper': paper
            })
        else:
            messages.error(request, "Invalid donation. Please check the amount and details.")
            return redirect('campaign_detail', id=paper.pk)

    return redirect('campaign_detail', id=paper.pk)


# =========================
# PUBLISHER VERIFY PAPER
# =========================
@login_required
def publisher_verify_paper(request, pk):
    paper = get_object_or_404(ResearchPaper, pk=pk)

    # Only publishers can verify papers
    if request.user.role != 'publisher':
        messages.error(request, "Only Publishers can verify papers.")
        return redirect('campaign_list')

    if request.method == 'POST':
        paper.publisher_verified = True
        paper.publisher_name = request.user.get_full_name() or request.user.username
        paper.verified_by_publisher = request.user
        paper.is_verified = True  # Also mark as system verified

        # Handle acceptance letter upload if provided
        if 'acceptance_letter' in request.FILES:
            paper.acceptance_letter = request.FILES['acceptance_letter']

        paper.save()

        # 🔔 IN-APP NOTIFICATION: Publisher verification
        if create_notification:
            paper_link = f"/research/campaign/{paper.pk}/"
            create_notification(
                user=paper.researcher,
                title="Paper Verified by Publisher ✅",
                message=f"Your paper '{paper.title}' has been verified by publisher {request.user.get_full_name() or request.user.username}.",
                notification_type='verification',
                link=paper_link
            )

        messages.success(request, f"Paper '{paper.title}' has been verified successfully.")
        return redirect('campaign_detail', id=paper.pk)

    return render(request, 'research/publisher_verify.html', {'paper': paper})


# =========================
# FUNDING AGENCY REVIEW
# =========================
@login_required
def agency_review_paper(request, pk):
    paper = get_object_or_404(ResearchPaper, pk=pk)

    # Only funding agencies can review and approve papers
    if request.user.role != 'funding_agency':
        messages.error(request, "Only Funding Agencies can review and approve papers.")
        return redirect('campaign_list')

    # Prepare keywords as list for template
    if paper.keywords:
        keywords_list = [k.strip() for k in paper.keywords.split(',') if k.strip()]
    else:
        keywords_list = []

    if request.method == 'POST':
        paper.agency_approved = True
        paper.approved_by_agency = request.user
        paper.agency_review_notes = request.POST.get('review_notes', '')
        paper.is_public = True
        paper.is_verified = True
        paper.save()

        # 🔔 IN-APP NOTIFICATION: Agency approval
        if create_notification:
            paper_link = f"/research/campaign/{paper.pk}/"
            create_notification(
                user=paper.researcher,
                title="Paper Approved by Funding Agency 🎉",
                message=f"Your paper '{paper.title}' has been approved for public crowdfunding by a funding agency.",
                notification_type='approval',
                link=paper_link
            )

        messages.success(request, f"Paper '{paper.title}' has been approved for public crowdfunding.")
        return redirect('campaign_detail', id=paper.pk)

    return render(request, 'research/agency_review.html', {
        'paper': paper,
        'keywords_list': keywords_list,
    })


# =========================
# NOTIFICATIONS LIST
# =========================
@login_required
def notifications_list(request):
    notifications = request.user.notifications.all()
    unread_count = notifications.filter(is_read=False).count()

    # Mark all as read when viewed
    request.user.notifications.filter(is_read=False).update(is_read=True)

    return render(request, 'research/notifications.html', {
        'notifications': notifications,
        'unread_count': unread_count,
    })


# =========================
# CHAT SYSTEM
# =========================
@login_required
def chat_view(request, pk, target_role):
    paper = get_object_or_404(ResearchPaper, pk=pk)
    user = request.user
    receiver = None

    if user.role == 'researcher':
        if target_role == 'publisher':
            if paper.verified_by_publisher:
                receiver = paper.verified_by_publisher
            else:
                msg = Message.objects.filter(research_paper=paper, receiver=user, sender__role='publisher').first()
                if msg:
                    receiver = msg.sender
                else:
                    messages.warning(request, "No publisher has initiated a conversation or verified this paper yet.")
                    return redirect('campaign_detail', id=paper.id)
        elif target_role == 'funding_agency':
            if not paper.publisher_verified:
                messages.error(request, "You cannot chat with a Funding Agency before Publisher verification.")
                return redirect('campaign_detail', id=paper.id)
            if paper.approved_by_agency:
                receiver = paper.approved_by_agency
            else:
                msg = Message.objects.filter(research_paper=paper, receiver=user, sender__role='funding_agency').first()
                if msg:
                    receiver = msg.sender
                else:
                    messages.warning(request, "No agency has initiated a conversation or approved this paper yet.")
                    return redirect('campaign_detail', id=paper.id)
        else:
            messages.error(request, "Invalid chat target.")
            return redirect('campaign_detail', id=paper.id)

    elif user.role == 'publisher':
        if target_role == 'researcher':
            receiver = paper.researcher
        elif target_role == 'funding_agency':
            if paper.approved_by_agency:
                receiver = paper.approved_by_agency
            else:
                msg = Message.objects.filter(research_paper=paper, receiver=user, sender__role='funding_agency').first()
                if msg:
                    receiver = msg.sender
                else:
                    messages.warning(request, "No agency has initiated a conversation or approved this paper yet.")
                    return redirect('campaign_detail', id=paper.id)
        else:
            messages.error(request, "Invalid chat target.")
            return redirect('campaign_detail', id=paper.id)

    elif user.role == 'funding_agency':
        if target_role == 'researcher':
            if not paper.publisher_verified:
                messages.error(request, "Cannot chat with researcher before publisher verification.")
                return redirect('campaign_detail', id=paper.id)
            receiver = paper.researcher
        elif target_role == 'publisher':
            if not paper.verified_by_publisher:
                messages.error(request, "No publisher has verified this paper yet.")
                return redirect('campaign_detail', id=paper.id)
            receiver = paper.verified_by_publisher
        else:
            messages.error(request, "Invalid chat target.")
            return redirect('campaign_detail', id=paper.id)
    else:
        messages.error(request, "You do not have permission to use the chat.")
        return redirect('campaign_detail', id=paper.id)

    # --- Build available chats for Sidebar ---
    available_chats = []

    def add_chat(role, target_user):
        if target_user:
            last_msg = Message.objects.filter(research_paper=paper).filter(
                Q(sender=user, receiver=target_user) | Q(sender=target_user, receiver=user)
            ).order_by('-timestamp').first()
            available_chats.append({
                'role': role,
                'name': target_user.username,
                'role_display': target_user.get_role_display() if hasattr(target_user, 'get_role_display') else role.replace('_', ' ').title(),
                'last_message': last_msg.message if last_msg else "No messages yet",
                'is_active': target_role == role
            })

    if user.role == 'researcher':
        pub_receiver = paper.verified_by_publisher
        if not pub_receiver:
            pub_msg = Message.objects.filter(research_paper=paper, receiver=user, sender__role='publisher').first()
            if pub_msg: pub_receiver = pub_msg.sender
        if pub_receiver: add_chat('publisher', pub_receiver)

        if paper.publisher_verified:
            ag_receiver = paper.approved_by_agency
            if not ag_receiver:
                ag_msg = Message.objects.filter(research_paper=paper, receiver=user, sender__role='funding_agency').first()
                if ag_msg: ag_receiver = ag_msg.sender
            if ag_receiver: add_chat('funding_agency', ag_receiver)

    elif user.role == 'publisher':
        add_chat('researcher', paper.researcher)
        ag_receiver = paper.approved_by_agency
        if not ag_receiver:
            ag_msg = Message.objects.filter(research_paper=paper, receiver=user, sender__role='funding_agency').first()
            if ag_msg: ag_receiver = ag_msg.sender
        if ag_receiver: add_chat('funding_agency', ag_receiver)

    elif user.role == 'funding_agency':
        if paper.publisher_verified:
            add_chat('researcher', paper.researcher)
            if paper.verified_by_publisher:
                add_chat('publisher', paper.verified_by_publisher)

    # Fetch previous messages between the user and the receiver for this paper
    msgs = Message.objects.filter(
        research_paper=paper
    ).filter(
        Q(sender=user, receiver=receiver) | Q(sender=receiver, receiver=user)
    ).order_by('timestamp')

    # Mark as read
    Message.objects.filter(
        research_paper=paper, receiver=user, sender=receiver, is_read=False
    ).update(is_read=True)

    context = {
        'paper': paper,
        'receiver': receiver,
        'chat_messages': msgs,
        'target_role': target_role,
        'available_chats': available_chats,
    }
    return render(request, 'research/chat.html', context)


# =========================
# PUBLISHER REJECT PAPER
# =========================
@login_required
def publisher_reject_paper(request, pk):
    paper = get_object_or_404(ResearchPaper, pk=pk)

    if request.user.role != 'publisher':
        messages.error(request, "Only Publishers can reject papers.")
        return redirect('campaign_list')

    if paper.publisher_verified:
        messages.warning(request, "This paper has already been verified. It cannot be rejected now.")
        return redirect('campaign_detail', id=paper.pk)

    if request.method == 'POST':
        form = RejectionForm(request.POST)
        if form.is_valid():
            reason = form.cleaned_data['reason']

            # Save rejection audit trail
            paper.publisher_rejected = True
            paper.publisher_rejection_reason = reason
            paper.rejected_by_publisher = request.user
            paper.publisher_rejected_at = timezone.now()
            # Explicitly reset verification flags so paper cannot proceed
            paper.publisher_verified = False
            paper.is_verified = False
            paper.is_public = False
            paper.agency_approved = False
            paper.save()

            # 🔔 IN-APP NOTIFICATION: Publisher rejection
            if create_notification:
                paper_link = f"/research/campaign/{paper.pk}/"
                create_notification(
                    user=paper.researcher,
                    title="Paper Rejected by Publisher ❌",
                    message=(
                        f"Your paper '{paper.title}' was rejected by publisher "
                        f"{request.user.get_full_name() or request.user.username}. "
                        f"Reason: {reason[:200]}"
                    ),
                    notification_type='verification',
                    link=paper_link
                )

            # 📧 EMAIL NOTIFICATION to researcher
            if paper.researcher.email:
                try:
                    send_mail(
                        subject=f"Research Paper Rejected: {paper.title}",
                        message=(
                            f"Dear {paper.researcher.get_full_name() or paper.researcher.username},\n\n"
                            f"We regret to inform you that your research paper titled "
                            f"\"{paper.title}\" has been reviewed and rejected by our publishing team.\n\n"
                            f"Reason for Rejection:\n{reason}\n\n"
                            f"You may revise your paper and resubmit it addressing the feedback above.\n\n"
                            f"Reviewed by: {request.user.get_full_name() or request.user.username}\n"
                            f"Date: {timezone.now().strftime('%B %d, %Y')}\n\n"
                            f"Research Grant Platform"
                        ),
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[paper.researcher.email],
                        fail_silently=True,
                    )
                except Exception as e:
                    print(f"Rejection Email Error: {e}")

            messages.warning(
                request,
                f"Paper '{paper.title}' has been rejected. The researcher has been notified."
            )
            return redirect('campaign_list')
        else:
            messages.error(request, "Please provide a valid rejection reason (minimum 10 characters).")
            return redirect('publisher_verify', pk=paper.pk)

    # GET: redirect to the verify page (modal triggers from there)
    return redirect('publisher_verify', pk=paper.pk)


# =========================
# FUNDING AGENCY REJECT PAPER
# =========================
@login_required
def agency_reject_paper(request, pk):
    paper = get_object_or_404(ResearchPaper, pk=pk)

    if request.user.role != 'funding_agency':
        messages.error(request, "Only Funding Agencies can reject papers.")
        return redirect('campaign_list')

    if paper.agency_approved:
        messages.warning(request, "This paper has already been approved. It cannot be rejected now.")
        return redirect('campaign_detail', id=paper.pk)

    if request.method == 'POST':
        form = RejectionForm(request.POST)
        if form.is_valid():
            reason = form.cleaned_data['reason']

            # Save rejection audit trail
            paper.agency_rejected = True
            paper.agency_rejection_reason = reason
            paper.rejected_by_agency = request.user
            paper.agency_rejected_at = timezone.now()
            # Explicitly reset all approval/public flags
            paper.agency_approved = False
            paper.is_public = False
            paper.is_verified = False
            paper.save()

            # 🔔 IN-APP NOTIFICATION: Agency rejection
            if create_notification:
                paper_link = f"/research/campaign/{paper.pk}/"
                create_notification(
                    user=paper.researcher,
                    title="Paper Rejected by Funding Agency ❌",
                    message=(
                        f"Your paper '{paper.title}' was not approved for crowdfunding by the funding agency. "
                        f"Reason: {reason[:200]}"
                    ),
                    notification_type='approval',
                    link=paper_link
                )

            # 📧 EMAIL NOTIFICATION to researcher
            if paper.researcher.email:
                try:
                    send_mail(
                        subject=f"Funding Application Rejected: {paper.title}",
                        message=(
                            f"Dear {paper.researcher.get_full_name() or paper.researcher.username},\n\n"
                            f"Your research paper \"{paper.title}\" has been reviewed by our funding agency "
                            f"and unfortunately has not been approved for public crowdfunding at this time.\n\n"
                            f"Reason for Rejection:\n{reason}\n\n"
                            f"We encourage you to address the feedback and resubmit.\n\n"
                            f"Reviewed by: {request.user.get_full_name() or request.user.username}\n"
                            f"Date: {timezone.now().strftime('%B %d, %Y')}\n\n"
                            f"Research Grant Platform"
                        ),
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        recipient_list=[paper.researcher.email],
                        fail_silently=True,
                    )
                except Exception as e:
                    print(f"Agency Rejection Email Error: {e}")

            messages.warning(
                request,
                f"Paper '{paper.title}' has been rejected. The researcher has been notified."
            )
            return redirect('campaign_list')
        else:
            messages.error(request, "Please provide a valid rejection reason (minimum 10 characters).")
            return redirect('agency_review', pk=paper.pk)

    # GET: redirect to the agency review page (modal triggers from there)
    return redirect('agency_review', pk=paper.pk)


# =============================
# MY CAMPAIGNS (Researcher Only)
# =============================
@login_required
def my_campaigns(request):
    """Researcher-only dashboard showing all their submitted papers with status filtering."""
    if request.user.role != 'researcher':
        messages.error(request, "This page is only accessible to Researchers.")
        return redirect('campaign_list')

    # ── Base queryset: all papers by this researcher ──────────────────────
    all_papers = ResearchPaper.objects.filter(
        researcher=request.user
    ).order_by('-created_at')

    # ── Tab / status filter ───────────────────────────────────────────────
    active_tab = request.GET.get('status', 'all')

    if active_tab == 'pending':
        # Not yet picked up by publisher, not rejected
        papers_qs = all_papers.filter(
            publisher_verified=False,
            publisher_rejected=False,
            agency_approved=False,
            agency_rejected=False,
        )
    elif active_tab == 'under_review':
        # Publisher verified → waiting for agency
        papers_qs = all_papers.filter(
            publisher_verified=True,
            agency_approved=False,
            agency_rejected=False,
        )
    elif active_tab == 'approved':
        papers_qs = all_papers.filter(agency_approved=True)
    elif active_tab == 'rejected':
        papers_qs = all_papers.filter(
            Q(publisher_rejected=True) | Q(agency_rejected=True)
        )
    else:
        active_tab = 'all'
        papers_qs = all_papers

    # ── Tab counts (always from full queryset) ────────────────────────────
    count_all = all_papers.count()
    count_pending = all_papers.filter(
        publisher_verified=False, publisher_rejected=False,
        agency_approved=False, agency_rejected=False
    ).count()
    count_under_review = all_papers.filter(
        publisher_verified=True, agency_approved=False, agency_rejected=False
    ).count()
    count_approved = all_papers.filter(agency_approved=True).count()
    count_rejected = all_papers.filter(
        Q(publisher_rejected=True) | Q(agency_rejected=True)
    ).count()

    # ── Annotate each paper with status metadata ──────────────────────────
    annotated = []
    for paper in papers_qs:
        # Determine completed state
        is_fully_funded = (
            paper.funding_required and
            paper.funding_required > 0 and
            paper.total_donated >= paper.funding_required
        )

        # Determine status label
        if paper.is_fund_released:
            label, color, icon = 'Funds Released', 'success', 'cash-stack'
        elif is_fully_funded:
            label, color, icon = 'Fully Funded', 'success', 'check-circle-fill'
        elif paper.agency_approved and paper.is_public and not paper.publisher_rejected and not paper.agency_rejected:
            label, color, icon = 'Active Funding', 'primary', 'circle-fill'
        elif paper.agency_rejected:
            label, color, icon = 'Rejected by Agency', 'danger', 'x-circle-fill'
            paper.rejected_reason = paper.agency_rejection_reason
            paper.rejected_by_user = paper.rejected_by_agency
            paper.rejected_at_time = paper.agency_rejected_at
        elif paper.publisher_rejected:
            label, color, icon = 'Rejected by Publisher', 'danger', 'x-circle-fill'
            paper.rejected_reason = paper.publisher_rejection_reason
            paper.rejected_by_user = paper.rejected_by_publisher
            paper.rejected_at_time = paper.publisher_rejected_at
        elif paper.publisher_verified:
            label, color, icon = 'Under Agency Review', 'info', 'hourglass-split'
        else:
            label, color, icon = 'Pending Review', 'warning', 'clock-history'

        paper.status_label = label
        paper.status_color = color
        paper.status_icon  = icon

        # Progress percentage (clamped 0-100)
        if paper.funding_required and paper.funding_required > 0:
            pct = float((paper.total_donated / paper.funding_required) * 100)
            paper.progress_val = round(min(max(pct, 0), 100), 1)
        else:
            paper.progress_val = 0.0

        # Days remaining
        if paper.created_at:
            days_passed = (timezone.now().date() - paper.created_at.date()).days
            paper.days_left_val = max(0, paper.duration_months * 30 - days_passed)
        else:
            paper.days_left_val = paper.duration_months * 30

        annotated.append(paper)

    # ── Pagination (9 cards per page → 3-column grid) ─────────────────────
    from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger
    paginator = Paginator(annotated, 9)
    page_number = request.GET.get('page', 1)
    try:
        page_obj = paginator.page(page_number)
    except (EmptyPage, PageNotAnInteger):
        page_obj = paginator.page(1)

    return render(request, 'research/my_campaigns.html', {
        'page_obj':           page_obj,
        'active_tab':         active_tab,
        'count_all':          count_all,
        'count_pending':      count_pending,
        'count_under_review': count_under_review,
        'count_approved':     count_approved,
        'count_rejected':     count_rejected,
    })


# =============================
# REPORTS AND RECEIPTS
# =============================
@login_required
def donation_receipt(request, donation_id):
    from funding.models import Donation
    donation = get_object_or_404(Donation, id=donation_id)
    
    # Security: Only the donor can view their receipt
    if request.user != donation.donor:
        messages.error(request, "You are not authorized to view this receipt.")
        return redirect('profile')

    return render(request, 'research/donation_receipt.html', {'donation': donation})


@login_required
def campaign_funding_report(request, pk):
    paper = get_object_or_404(ResearchPaper, pk=pk)

    # Security: Only researcher of the paper can view funding report
    if request.user != paper.researcher:
        messages.error(request, "You are not authorized to view this report.")
        return redirect('campaign_detail', id=paper.pk)

    donations = paper.donations.select_related('donor').order_by('-created_at')

    return render(request, 'research/campaign_funding_report.html', {
        'paper': paper,
        'donations': donations
    })


# =============================
# FUND RELEASE
# =============================
@login_required
def release_funds(request, pk):
    """
    Funding agency releases funds for a successfully completed campaign.
    """
    if request.user.role != 'funding_agency':
        messages.error(request, "Only Funding Agency users can release funds.")
        return redirect('campaign_detail', id=pk)

    paper = get_object_or_404(ResearchPaper, pk=pk)

    # Validate release conditions
    if not paper.agency_approved or not paper.is_public:
        messages.error(request, "Funds cannot be released for unapproved or non-public campaigns.")
        return redirect('campaign_detail', id=pk)

    if paper.is_rejected:
        messages.error(request, "Funds cannot be released for rejected campaigns.")
        return redirect('campaign_detail', id=pk)

    if paper.total_donated < paper.funding_required:
        messages.error(request, "Funds cannot be released. Campaign has not reached its funding goal.")
        return redirect('campaign_detail', id=pk)

    if paper.is_fund_released:
        messages.error(request, "Funds have already been released for this campaign.")
        return redirect('campaign_detail', id=pk)

    if request.method == 'POST':
        release_note = request.POST.get('release_note', '')

        paper.is_fund_released = True
        paper.fund_released_at = timezone.now()
        paper.fund_released_by = request.user
        paper.release_note = release_note
        paper.save(update_fields=['is_fund_released', 'fund_released_at', 'fund_released_by', 'release_note'])

        messages.success(request, f"Funds for '{paper.title}' have been successfully marked as released.")

        # Notify researcher
        if create_notification:
            paper_link = f"/research/campaign/{paper.pk}/"
            create_notification(
                user=paper.researcher,
                title="Funds Released! 🎉",
                message=f"The funding agency has officially released the funds for your campaign '{paper.title}'.",
                notification_type='general',
                link=paper_link
            )

        return redirect('campaign_detail', id=paper.pk)

    return redirect('campaign_detail', id=paper.pk)


# =============================
# AI CHATBOT ASSISTANT
# =============================

# Out-of-scope keywords that signal clearly unrelated questions
_OUT_OF_SCOPE_SIGNALS = [
    "weather", "joke", "recipe", "movie", "sports", "football", "cricket",
    "stock", "crypto", "bitcoin", "news", "politics", "history", "geography",
    "capital of", "who is the president", "translate", "language", "poem",
    "song", "music", "game", "celebrity", "actor", "actress", "anime",
    "manga", "covid", "virus", "health tip", "diet", "fitness", "workout",
    "travel", "hotel", "flight", "booking", "relationship", "love", "dating",
]

# Platform-related rule-based knowledge base (priority ordered)
_PLATFORM_RULES = [
    # ── Greetings ──────────────────────────────────────────────────────────
    {
        "keywords": ["hi", "hello", "hey", "good morning", "good evening", "help me", "what can you do"],
        "response": (
            "Hello! 👋 I'm the AI Assistant for the **Intelligent Platform for Research Publications Grant**. "
            "I can help with paper submission, publisher verification, funding agency approval, donations, "
            "AI text mining, secure chat, notifications, and fund release. How can I assist you?"
        ),
    },

    # ── Platform overview ──────────────────────────────────────────────────
    {
        "keywords": ["what is this platform", "what is this system", "system purpose", "about this platform",
                     "what does this platform do", "explain this platform"],
        "response": (
            "This is the **Intelligent Platform for Research Publications Grant** — an AI-powered academic "
            "crowdfunding system. It helps researchers secure funding for their publications by connecting "
            "them with Publishers (who verify papers), Funding Agencies (who approve campaigns), and Donors "
            "(who contribute funds). AI text mining automates summarization, keyword extraction, domain "
            "classification, and similarity/plagiarism detection."
        ),
    },
    {
        "keywords": ["how does this platform work", "how does it work", "explain the workflow",
                     "platform workflow", "how does the system work"],
        "response": (
            "The workflow is: 1️⃣ **Researcher** submits a paper with PDF and funding goal. "
            "2️⃣ **Publisher** verifies the paper and uploads an acceptance letter. "
            "3️⃣ **Funding Agency** reviews and approves it for public crowdfunding. "
            "4️⃣ **Donors** browse public campaigns and contribute funds. "
            "5️⃣ Once fully funded, the **Funding Agency** releases the funds to the researcher."
        ),
    },

    # ── User roles ─────────────────────────────────────────────────────────
    {
        "keywords": ["who can use", "user roles", "roles in the platform", "types of users",
                     "what roles", "who is this for"],
        "response": (
            "The platform has **4 roles**:\n"
            "• **Researcher** – Submits research papers and tracks campaign funding.\n"
            "• **Publisher** – Reviews and verifies submitted papers.\n"
            "• **Funding Agency** – Approves verified papers for crowdfunding and releases funds.\n"
            "• **Donor** – Browses approved campaigns and donates to support research."
        ),
    },

    # ── Researcher registration & profile ──────────────────────────────────
    {
        "keywords": ["how to register", "researcher registration", "sign up", "create account",
                     "register as researcher"],
        "response": (
            "To register, click **Sign Up** on the platform, choose the **Researcher** role, "
            "and fill in your name, email, and password. After logging in, complete your profile "
            "by adding a bio and optionally a profile picture."
        ),
    },
    {
        "keywords": ["profile picture", "update profile", "edit profile", "researcher profile"],
        "response": (
            "Researchers can update their profile from the **Profile** page — including their full name, "
            "bio, and profile picture. A complete profile builds credibility with publishers and donors."
        ),
    },

    # ── Paper submission ───────────────────────────────────────────────────
    {
        "keywords": ["how to submit", "submit paper", "paper submission", "how can researcher submit",
                     "submit research", "upload paper", "new submission"],
        "response": (
            "To submit a paper, go to **Submit Paper** in your dashboard and fill in:\n"
            "• Title, Abstract, Category/Domain\n"
            "• Supervisor name and email\n"
            "• Funding goal and campaign duration\n"
            "• Upload your PDF manuscript\n"
            "The platform will automatically run AI text mining on submission."
        ),
    },
    {
        "keywords": ["what details are required", "required fields", "submission details",
                     "what information needed", "what do i need to submit"],
        "response": (
            "Required submission details: **Title**, **Abstract**, **Research Category**, "
            "**Supervisor Email**, **Duration (months)**, **Funding Required (amount)**, "
            "and the **PDF manuscript upload**. All fields are mandatory."
        ),
    },
    {
        "keywords": ["pdf upload", "upload pdf", "pdf manuscript"],
        "response": (
            "Researchers must upload their research paper as a **PDF file**. "
            "The platform extracts text from the PDF for AI analysis including summarization, "
            "keyword extraction, domain classification, and similarity detection."
        ),
    },
    {
        "keywords": ["supervisor", "supervisor email", "supervisor information"],
        "response": (
            "During paper submission, researchers must provide their **Supervisor's name and email**. "
            "This helps publishers and funding agencies validate the paper's academic affiliation."
        ),
    },

    # ── AI text mining ─────────────────────────────────────────────────────
    {
        "keywords": ["ai features", "what ai", "text mining", "artificial intelligence", "ai analysis",
                     "ai text mining", "groq", "llama"],
        "response": (
            "The platform uses **AI Text Mining** powered by Groq/Llama:\n"
            "• **Donor-Friendly Summary** – Converts the abstract into a compelling funding pitch.\n"
            "• **Keyword Extraction** – Identifies key technical terms from the paper.\n"
            "• **Domain Classification** – Categorizes the research into its academic field.\n"
            "• **Similarity Detection** – Flags papers with >70% overlap with existing submissions."
        ),
    },
    {
        "keywords": ["donor friendly summary", "ai summary", "abstract summary", "summarization"],
        "response": (
            "The platform uses **Groq's Llama 3.3 70B** model to convert the technical abstract "
            "into a clear, engaging, donor-friendly summary (max 130 words) that explains the "
            "research impact in simple language for potential funders."
        ),
    },
    {
        "keywords": ["keyword extraction", "extract keywords", "keywords"],
        "response": (
            "After submission, the AI automatically extracts **8–12 technical keywords** from the "
            "paper's abstract using Groq/Llama. These keywords help categorize the research and "
            "improve campaign discoverability for donors."
        ),
    },
    {
        "keywords": ["domain classification", "research domain", "classify research", "research category"],
        "response": (
            "The AI classifies each submitted paper into a **research domain** (e.g., Computer Science, "
            "Medicine, Engineering) based on the abstract content. This helps donors and agencies "
            "filter and find relevant research campaigns."
        ),
    },
    {
        "keywords": ["similarity detection", "how does similarity work", "suspicious submission",
                     "plagiarism", "duplicate detection", "cosine similarity", "tfidf"],
        "response": (
            "The platform uses **NLP-based Similarity Detection** (TF-IDF + Cosine Similarity) to "
            "compare newly submitted PDFs against all existing papers on the platform. "
            "If similarity exceeds **70%**, the submission is flagged as suspicious for manual review. "
            "This prevents duplicate or plagiarized submissions."
        ),
    },

    # ── Publisher workflow ─────────────────────────────────────────────────
    {
        "keywords": ["what does publisher do", "publisher role", "publisher verification",
                     "publisher verify", "publisher workflow"],
        "response": (
            "A **Publisher** reviews newly submitted research papers. They check the paper's "
            "authenticity, quality, and validity. If approved, they upload an **Acceptance Letter** "
            "and mark the paper as verified — which forwards it to the Funding Agency for review."
        ),
    },
    {
        "keywords": ["acceptance letter", "upload acceptance", "publisher accept"],
        "response": (
            "When a publisher verifies a paper, they can upload an **Acceptance Letter** (PDF/image) "
            "as official proof of publication acceptance. This letter is visible to the funding agency."
        ),
    },
    {
        "keywords": ["publisher reject", "publisher rejection", "rejected by publisher"],
        "response": (
            "If a publisher rejects a paper, they must provide a **rejection reason**. "
            "The researcher is notified in-app and by email with the reason. "
            "Rejected papers cannot proceed to funding agencies or accept donations."
        ),
    },

    # ── Funding Agency workflow ────────────────────────────────────────────
    {
        "keywords": ["what does funding agency do", "agency role", "agency review",
                     "funding agency workflow", "agency approval"],
        "response": (
            "A **Funding Agency** reviews publisher-verified papers. If the research meets quality and "
            "funding criteria, they **approve** it — making the campaign public and open for donations. "
            "After full funding is reached, the agency also **releases the funds** to the researcher."
        ),
    },
    {
        "keywords": ["agency approve", "agency approved", "approved for crowdfunding"],
        "response": (
            "Once a Funding Agency approves a paper, it becomes a **public campaign** visible to all donors. "
            "Donors can then browse and contribute to the campaign until the funding goal is reached."
        ),
    },
    {
        "keywords": ["agency reject", "agency rejection", "rejected by agency"],
        "response": (
            "If a Funding Agency rejects a paper, they must provide a rejection reason. "
            "The researcher is notified in-app and by email. The campaign remains private "
            "and cannot accept donations."
        ),
    },

    # ── Public campaigns & donations ───────────────────────────────────────
    {
        "keywords": ["public campaign", "campaign visible", "campaign visibility",
                     "when is campaign public", "how does campaign go public"],
        "response": (
            "A campaign becomes **publicly visible** only after it has been:\n"
            "1. ✅ Verified by a Publisher\n"
            "2. ✅ Approved by a Funding Agency\n"
            "Until both steps are complete, the campaign remains private and accepts no donations."
        ),
    },
    {
        "keywords": ["browse campaigns", "donor browse", "find campaigns", "discover research"],
        "response": (
            "Donors can browse all **approved, public campaigns** from the Campaign List page. "
            "Each campaign shows the research title, domain, funding goal, amount raised, "
            "supporters count, and a donor-friendly AI summary."
        ),
    },
    {
        "keywords": ["how to donate", "how can donor donate", "donation process",
                     "how does donation work", "donate to campaign"],
        "response": (
            "To donate: 1️⃣ Browse public campaigns. 2️⃣ Click on a campaign. "
            "3️⃣ Enter your donation amount. 4️⃣ Submit — a **simulated payment** is processed instantly. "
            "5️⃣ A unique **Transaction ID** is generated and a receipt is available in your profile."
        ),
    },
    {
        "keywords": ["is payment real", "real payment", "payment gateway", "online payment"],
        "response": (
            "⚠️ **Payment is simulated** for this FYP demo. No real money is transferred and "
            "no real payment gateway (like Stripe or PayPal) is integrated. "
            "The system generates a fake transaction ID to simulate the payment experience."
        ),
    },
    {
        "keywords": ["transaction id", "txn id", "transaction number", "payment id"],
        "response": (
            "After a successful (simulated) donation, the platform generates a unique "
            "**Transaction ID** in the format `TXN-XXXXXXXX`. This ID is stored with the donation "
            "record and appears on your **donation receipt**."
        ),
    },
    {
        "keywords": ["donation receipt", "payment receipt", "view receipt", "receipt"],
        "response": (
            "After donating, you can view and print your **Donation Receipt** from your Profile page "
            "under Donation History. The receipt shows the paper title, amount, transaction ID, date, and status."
        ),
    },
    {
        "keywords": ["donation history", "my donations", "past donations", "donated before"],
        "response": (
            "Donors can view all their past contributions under **My Donations** in their profile. "
            "Each entry shows the campaign, amount, transaction ID, date, and a link to the receipt."
        ),
    },
    {
        "keywords": ["funding progress", "how much funded", "funding goal", "funding status"],
        "response": (
            "Each campaign displays a **funding progress bar** showing total donations vs. the funding goal. "
            "The percentage, total donated amount, and number of supporters are shown in real time."
        ),
    },
    {
        "keywords": ["supporters count", "number of donors", "how many supporters"],
        "response": (
            "Each campaign tracks the **number of unique supporters** who have donated. "
            "This count updates automatically after each successful donation."
        ),
    },
    {
        "keywords": ["fully funded", "funding complete", "100 percent funded", "goal reached"],
        "response": (
            "When a campaign's total donations reach or exceed its **funding goal**, it is marked as "
            "**Fully Funded**. The Funding Agency is then eligible to release the funds to the researcher."
        ),
    },

    # ── Fund release ───────────────────────────────────────────────────────
    {
        "keywords": ["who releases funds", "who can release", "fund release process", "release funds",
                     "how are funds released"],
        "response": (
            "Only the **Funding Agency** can release funds. After a campaign is fully funded, "
            "the agency reviews it and marks funds as released. The researcher receives an in-app "
            "notification confirming the fund release."
        ),
    },
    {
        "keywords": ["can donor release", "why can't donor release", "donor release funds"],
        "response": (
            "❌ **Donors cannot release funds.** Donors only contribute money. "
            "Fund release is a controlled action reserved exclusively for the **Funding Agency**, "
            "who verifies all conditions are met before authorizing the release."
        ),
    },

    # ── Notifications ──────────────────────────────────────────────────────
    {
        "keywords": ["notification", "notifications", "alerts", "in-app alert",
                     "how do notifications work", "email notification"],
        "response": (
            "The platform sends **in-app notifications** and **email alerts** for key events:\n"
            "• Paper submitted / verified / rejected\n"
            "• Agency approval / rejection\n"
            "• New donation received\n"
            "• Funds released\n"
            "All notifications appear in the 🔔 bell icon in the top navigation bar."
        ),
    },

    # ── Secure chat ────────────────────────────────────────────────────────
    {
        "keywords": ["is chat secure", "secure chat", "secure communication", "chat feature",
                     "how does chat work", "messaging"],
        "response": (
            "Yes, the platform has a **secure, role-based real-time chat** powered by "
            "**Django Channels / WebSockets**. Chat is only available between:\n"
            "• Researcher ↔ Publisher\n"
            "• Researcher ↔ Funding Agency\n"
            "• Publisher ↔ Funding Agency\n"
            "Donors and other roles cannot initiate private chats."
        ),
    },
    {
        "keywords": ["who can chat", "chat permissions", "chat roles", "who can message"],
        "response": (
            "Chat access is **role-restricted**:\n"
            "• **Researcher** can chat with their verifying Publisher and the reviewing Funding Agency.\n"
            "• **Publisher** can chat with the Researcher and the Funding Agency.\n"
            "• **Funding Agency** can chat with the Researcher and Publisher.\n"
            "• **Donors** do not have chat access."
        ),
    },

    # ── Dashboards ─────────────────────────────────────────────────────────
    {
        "keywords": ["dashboard", "role-based dashboard", "researcher dashboard",
                     "publisher dashboard", "agency dashboard", "donor dashboard"],
        "response": (
            "Each role has a **dedicated dashboard**:\n"
            "• **Researcher** – Tracks submitted papers, funding progress, and campaign status.\n"
            "• **Publisher** – Views papers awaiting verification.\n"
            "• **Funding Agency** – Reviews verified papers, approves/rejects, and releases funds.\n"
            "• **Donor** – Browses campaigns and tracks their donation history."
        ),
    },

    # ── Rejected/pending campaign restrictions ─────────────────────────────
    {
        "keywords": ["rejected campaign", "pending campaign", "can rejected paper get donations",
                     "restrictions on rejected"],
        "response": (
            "**Rejected and Pending** campaigns cannot receive donations. "
            "A campaign must pass both Publisher verification and Funding Agency approval to become "
            "public. Only public campaigns are visible to donors and open for contributions."
        ),
    },

    # ── Technologies ───────────────────────────────────────────────────────
    {
        "keywords": ["technologies used", "tech stack", "built with", "what technologies",
                     "framework used", "which framework", "django"],
        "response": (
            "The platform is built with:\n"
            "• **Backend**: Python / Django 5\n"
            "• **Frontend**: Bootstrap 5 + custom CSS\n"
            "• **Real-time Chat**: Django Channels + WebSockets\n"
            "• **AI**: Groq API (Llama 3.3 70B) + NLP (TF-IDF/Cosine Similarity)\n"
            "• **Database**: SQLite (dev) / PostgreSQL (production)\n"
            "• **Static Files**: Whitenoise\n"
            "• **Async Server**: Daphne (ASGI)"
        ),
    },
    {
        "keywords": ["which database", "database used", "sqlite", "postgresql"],
        "response": (
            "The platform uses **SQLite** for local development (no setup required). "
            "For production deployment, it supports **PostgreSQL** via the `DATABASE_URL` environment variable. "
            "The `dj-database-url` library handles the switch automatically."
        ),
    },
    {
        "keywords": ["development setup", "production setup", "dev vs production", "how to run",
                     "environment setup"],
        "response": (
            "**Development**: SQLite database, InMemory channel layer, console email backend — no extra services needed.\n"
            "**Production**: PostgreSQL (via `DATABASE_URL`), Redis channel layer (via `REDIS_URL`), "
            "SMTP email, and Daphne as the ASGI server."
        ),
    },
    {
        "keywords": ["websocket", "django channels", "channels", "real-time", "asgi"],
        "response": (
            "The platform uses **Django Channels** with **WebSockets** for real-time secure chat. "
            "In development, the InMemory channel layer is used. "
            "In production, a **Redis** channel layer is required for multi-process WebSocket support. "
            "The ASGI server is **Daphne**."
        ),
    },
    {
        "keywords": ["security", "role-based access", "access control", "authorization",
                     "permission", "who can access"],
        "response": (
            "The platform enforces strict **role-based access control**:\n"
            "• Each view checks the user's role before allowing access.\n"
            "• Sensitive operations (verify, approve, release funds) are restricted to specific roles.\n"
            "• Chatbot only guides users — it never performs actions like approving or releasing funds.\n"
            "• User data is kept private; the chatbot never exposes personal information."
        ),
    },
    {
        "keywords": ["future scope", "future features", "planned features", "improvements",
                     "what can be improved"],
        "response": (
            "Potential future improvements include:\n"
            "• Integration with a **real payment gateway** (Stripe/PayPal)\n"
            "• **Advanced plagiarism detection** using external APIs\n"
            "• **Mobile app** (React Native / Flutter)\n"
            "• **AI peer review** assistance for publishers\n"
            "• **Multi-language support** for international researchers\n"
            "• **Blockchain-based** fund release verification"
        ),
    },

    # ── Generic keyword fallbacks ──────────────────────────────────────────
    {
        "keywords": ["submit", "submission", "upload", "new paper"],
        "response": (
            "Researchers submit papers via the **Submit Paper** form. Required: title, abstract, "
            "category, supervisor email, funding goal, duration, and PDF upload."
        ),
    },
    {
        "keywords": ["publisher", "verify", "verification", "accept paper"],
        "response": (
            "Publishers review and verify submitted papers. Verified papers are forwarded to "
            "the Funding Agency. Publishers can also reject papers with a reason."
        ),
    },
    {
        "keywords": ["agency", "approve", "approval", "funding agency"],
        "response": (
            "Funding Agencies approve publisher-verified papers for public crowdfunding and "
            "release funds once the campaign is fully funded."
        ),
    },
    {
        "keywords": ["donate", "donation", "donor", "contribute", "fund campaign"],
        "response": (
            "Donors browse public campaigns and contribute funds. Payment is simulated (FYP demo). "
            "A Transaction ID and receipt are generated after each donation."
        ),
    },
    {
        "keywords": ["release", "fund release", "release fund"],
        "response": (
            "Only the **Funding Agency** can release funds after a campaign is fully funded "
            "and all verification conditions are confirmed."
        ),
    },
    {
        "keywords": ["ai", "nlp", "summary", "keyword", "classification", "similarity"],
        "response": (
            "The platform uses Groq/Llama AI for summarization, keyword extraction, and domain "
            "classification. NLP (TF-IDF + Cosine Similarity) detects suspicious/duplicate submissions."
        ),
    },
    {
        "keywords": ["chat", "message", "communication", "websocket"],
        "response": (
            "Secure role-based real-time chat is available via Django Channels/WebSockets "
            "between Researchers, Publishers, and Funding Agencies."
        ),
    },
    {
        "keywords": ["notification", "alert", "email"],
        "response": (
            "In-app notifications and email alerts are sent for key events: verification, "
            "approval, rejection, donations, and fund release."
        ),
    },
    {
        "keywords": ["reject", "rejection", "rejected"],
        "response": (
            "Rejected papers are notified in-app and by email with the rejection reason. "
            "Rejected campaigns cannot become public or accept donations."
        ),
    },
    {
        "keywords": ["status", "track", "campaign status", "paper status"],
        "response": (
            "Track paper status in **My Campaigns**. Statuses: Pending → Under Review → "
            "Approved (public) or Rejected."
        ),
    },
]

# System prompt for Groq API
_SYSTEM_PROMPT = (
    "You are the official AI assistant for the Intelligent Platform for Research Publications Grant.\n\n"
    "You must answer questions related to this platform, including paper submission, publisher verification, "
    "funding agency approval, donations, simulated payment, AI text mining, similarity detection, secure chat, "
    "notifications, profile picture, campaign status, and fund release.\n\n"
    "You may respond politely to greetings, thanks, and closing messages.\n"
    "For greetings like hi/hello, reply naturally and ask how you can help with the platform.\n"
    "For messages like 'no questions', 'nothing', or 'that\\'s all', reply politely and end the conversation naturally.\n"
    "For thanks, reply politely.\n\n"
    "Do not answer unrelated factual/general questions such as weather, politics, jokes, math, programming help, or personal advice.\n"
    "If unrelated, politely say you can only help with this Research Publications Grant platform.\n\n"
    "Important facts:\n"
    "- Payment is simulated for FYP demo, not real payment gateway.\n"
    "- Donors donate only; they do not release funds.\n"
    "- Funding Agency releases funds after verification and full funding.\n"
    "- Chat uses Django Channels/WebSockets.\n"
    "- Database is SQLite for development and PostgreSQL-ready for production.\n"
    "- AI text mining uses Groq/Llama plus NLP similarity detection.\n"
    "- Keep answers short, clear, professional, and project-specific."
)

_OUT_OF_SCOPE_REPLY = (
    "I can only help with this Research Publications Grant platform, such as paper submission, "
    "verification, approval, donations, AI analysis, secure chat, notifications, and fund release."
)


def _is_out_of_scope(message: str) -> bool:
    """Return True if the message clearly has no relation to the platform."""
    return any(signal in message for signal in _OUT_OF_SCOPE_SIGNALS)


def _rule_based_response(message: str):
    """Return the first matching rule-based response, or None."""
    for rule in _PLATFORM_RULES:
        if any(kw in message for kw in rule["keywords"]):
            return rule["response"]
    return None


def _groq_response(message: str):
    """Call Groq/Llama API. Returns response string or None on failure."""
    try:
        from groq import Groq
        from django.conf import settings
        api_key = getattr(settings, 'GROQ_API_KEY', None)
        if not api_key:
            return None
        groq_client = Groq(api_key=api_key)
        completion = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ],
            temperature=0.4,
            max_tokens=300,
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        print(f"[Chatbot] Groq API error: {e}")
        return None


def chatbot_response(request):
    """
    AI Chatbot endpoint for the Research Publications Grant Platform.
    """
    if request.method != 'POST':
        return JsonResponse({"response": "Invalid request method."}, status=400)

    try:
        data = json.loads(request.body)
        raw_message = data.get('message', '').strip()

        if not raw_message:
            return JsonResponse({"response": "Please type a question to get started."})

        # Try Groq/Llama API (primary)
        ai_reply = _groq_response(raw_message)
        if ai_reply:
            return JsonResponse({"response": ai_reply})

        # Fallback if Groq API fails
        clean = ' '.join(raw_message.lower().split())
        
        if _is_out_of_scope(clean):
            return JsonResponse({"response": _OUT_OF_SCOPE_REPLY})

        rule_reply = _rule_based_response(clean)
        if rule_reply:
            return JsonResponse({"response": rule_reply})

        return JsonResponse({"response": _OUT_OF_SCOPE_REPLY})

    except Exception as e:
        print(f"[Chatbot] Unexpected error: {e}")
        return JsonResponse(
            {"response": "Sorry, I encountered an error. Please try again later."},
            status=500,
        )
