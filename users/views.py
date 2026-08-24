from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .forms import CustomUserCreationForm, UserProfileForm
from .models import CustomUser


def register(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save(commit=False)
            # Ensure role is explicitly saved from cleaned form data
            user.role = form.cleaned_data.get('role', 'researcher')
            user.save()
            username = form.cleaned_data.get('username')
            messages.success(request, f'Account created for {username}! Welcome to ResearchFund.')
            # Auto-login after registration
            authenticated_user = authenticate(
                username=user.username,
                password=form.cleaned_data['password1']
            )
            if authenticated_user:
                login(request, authenticated_user)
            return redirect('campaign_list')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomUserCreationForm()
    return render(request, 'users/register.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('campaign_list')


@login_required
def profile(request):
    user = request.user
    context = {
        'user': user,
    }

    # Researcher: pass their submitted papers
    if user.role == 'researcher':
        papers = user.researchpaper_set.all().order_by('-created_at')
        context['papers'] = papers

    # Donor: pass their donation history with related paper info
    elif user.role == 'donor':
        try:
            donations = user.donations.select_related('research_paper').all().order_by('-created_at')
            total_donated = sum(d.amount for d in donations)
            context['donations'] = donations
            context['total_donated'] = total_donated
        except Exception:
            context['donations'] = []
            context['total_donated'] = 0

    # Publisher: pass pending, verified and rejected papers
    elif user.role == 'publisher':
        from research.models import ResearchPaper
        # Pending = not yet reviewed by publisher (not verified, not rejected by anyone)
        pending_papers = ResearchPaper.objects.filter(
            publisher_verified=False,
            publisher_rejected=False,
            agency_rejected=False,
        ).order_by('-created_at')
        verified_papers = ResearchPaper.objects.filter(verified_by_publisher=user).order_by('-created_at')
        rejected_papers = ResearchPaper.objects.filter(rejected_by_publisher=user).order_by('-created_at')
        context['pending_papers'] = pending_papers
        context['verified_papers'] = verified_papers
        context['rejected_papers'] = rejected_papers

    # Funding Agency: pass pending, approved and rejected papers
        # Funding Agency: pass pending, approved and rejected papers
    elif user.role == 'funding_agency':
        from research.models import ResearchPaper
        # Pending = publisher-verified, not yet approved or rejected by agency
        pending_approvals = ResearchPaper.objects.filter(
            publisher_verified=True,
            agency_approved=False,
            agency_rejected=False,
        ).order_by('-created_at')
        
        all_approved = ResearchPaper.objects.filter(approved_by_agency=user).order_by('-created_at')
        rejected_papers = ResearchPaper.objects.filter(rejected_by_agency=user).order_by('-created_at')
        
        # Categorize approved campaigns
        approved_papers = []
        pending_fund_release = []
        funds_released = []
        
        for p in all_approved:
            if p.is_fund_released:
                funds_released.append(p)
            elif p.total_donated >= p.funding_required:
                pending_fund_release.append(p)
            else:
                approved_papers.append(p)

        context['pending_approvals'] = pending_approvals
        context['approved_papers'] = approved_papers
        context['pending_fund_release'] = pending_fund_release
        context['funds_released'] = funds_released
        context['rejected_papers'] = rejected_papers

    return render(request, 'users/profile.html', context)


@login_required
def profile_edit(request):
    user = request.user
    if request.method == 'POST':
        form = UserProfileForm(request.POST, request.FILES, instance=user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile was successfully updated!')
            return redirect('profile')
        else:
            messages.error(request, 'Please correct the error below.')
    else:
        form = UserProfileForm(instance=user)
    
    return render(request, 'users/profile_edit.html', {'form': form})
