import os
import django
import sys
from io import BytesIO
from django.core.files.uploadedfile import SimpleUploadedFile

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'research_grant_platform.settings')
django.setup()

from django.test import Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from research.models import ResearchPaper
from funding.models import Donation

User = get_user_model()
c = Client(SERVER_NAME='127.0.0.1')

bugs_found = []
pages_tested = []

def test_page(url, user=None, method='get', data=None, expected_status=200):
    pages_tested.append(f"{method.upper()} {url} (user: {user.username if user else 'Anonymous'})")
    if user:
        c.force_login(user)
    else:
        c.logout()

    try:
        if method == 'get':
            response = c.get(url)
        else:
            response = c.post(url, data=data)
        
        if response.status_code != expected_status and response.status_code not in [301, 302]:
            bugs_found.append(f"Expected status {expected_status} for {url}, got {response.status_code}")
            if hasattr(response, 'context') and response.context and 'form' in response.context:
                print(f"Form errors for {url}:", response.context['form'].errors)
            return response, False
        return response, True
    except Exception as e:
        bugs_found.append(f"Error accessing {url}: {e}")
        return None, False

def get_or_create_user(username, role):
    user = User.objects.filter(username=username).first()
    if not user:
        user = User.objects.create_user(username=username, email=f"{username}@example.com", password="Password123!", role=role)
    return user

def run_tests():
    # Setup users
    researcher = get_or_create_user('test_res', 'researcher')
    publisher = get_or_create_user('test_pub', 'publisher')
    agency = get_or_create_user('test_agency', 'funding_agency')
    donor = get_or_create_user('test_donor', 'donor')

    # 1. Test Registration
    print("Testing Registration...")
    import random
    uname = f"qa_res_{random.randint(1000, 9999)}"
    resp, ok = test_page('/users/register/', method='post', data={
        'username': uname, 'email': f'{uname}@example.com', 
        'password1': 'QApass123!', 'password2': 'QApass123!', 'role': 'researcher'
    }, expected_status=302)
    
    # 2. Test Paper Submission
    print("Testing Submission...")
    pdf_file = SimpleUploadedFile("test_paper.pdf", b"file_content", content_type="application/pdf")
    resp, ok = test_page('/research/submit/', user=researcher, method='post', data={
        'title': f'QA Test Paper {random.randint(1000, 9999)}',
        'category': 'ai_ml',
        'abstract': 'This is a test abstract for AI to summarize. It contains some text about deep learning and natural language processing which are domains in artificial intelligence.',
        'supervisor_email': 'sup@example.com',
        'duration_months': 12,
        'pdf': pdf_file,
        'funding_required': 1000,
    }, expected_status=302)

    paper = ResearchPaper.objects.filter(title__startswith='QA Test Paper').last()
    if not paper:
        bugs_found.append("Paper submission failed.")
    else:
        print("Paper created:", paper.title)
        
        # 3. Publisher verification
        print("Testing Publisher Verification...")
        resp, ok = test_page(f'/research/campaign/{paper.id}/publisher-verify/', user=publisher, method='post', data={'action': 'verify'}, expected_status=302)
        paper.refresh_from_db()
        if paper.publisher_verified == False:
            bugs_found.append(f"Publisher verify failed.")

        # 4. Funding Agency approval
        print("Testing Funding Agency Approval...")
        resp, ok = test_page(f'/research/campaign/{paper.id}/agency-review/', user=agency, method='post', data={'action': 'approve'}, expected_status=302)
        paper.refresh_from_db()
        if not paper.agency_approved:
            bugs_found.append("Funding Agency approve failed.")

        # 5. Donor Campaign View
        print("Testing Donor Campaign View...")
        resp, ok = test_page(f'/research/campaign/{paper.id}/', user=donor)
        if resp:
            html = resp.content.decode('utf-8')
            if 'QA Test Paper' not in html:
                bugs_found.append("Campaign page does not show paper title.")

            # 6. Donation Simulation
            print("Testing Donation...")
            resp, ok = test_page(f'/research/campaign/{paper.id}/donate/', user=donor, method='post', data={
                'amount': 500,
                'payment_method': 'card',
                'stripeToken': 'tok_visa'
            })
            
            # 7. Receipt
            donation = Donation.objects.filter(research_paper=paper, donor=donor).last()
            if donation:
                test_page(f'/research/receipt/{donation.id}/', user=donor)
            else:
                bugs_found.append("Donation was not created.")

            # 8. Progress
            paper.refresh_from_db()
            if paper.total_donated != 500:
                bugs_found.append(f"Campaign progress not updated: {paper.total_donated}")

            # 9. Fund Release (Should fail because it's only 500/1000)
            test_page(f'/research/campaign/{paper.id}/release-funds/', user=agency, method='post', data={}, expected_status=302)
            paper.refresh_from_db()
            if paper.is_fund_released:
                bugs_found.append("Fund should not be released since it is not fully funded.")

            # Let's add another donation of 500
            resp, ok = test_page(f'/research/campaign/{paper.id}/donate/', user=donor, method='post', data={
                'amount': 500,
                'payment_method': 'card',
                'stripeToken': 'tok_visa'
            })
            
            # Now test fund release
            test_page(f'/research/campaign/{paper.id}/release-funds/', user=agency, method='post', data={}, expected_status=302)
            paper.refresh_from_db()
            if not paper.is_fund_released:
                bugs_found.append("Fund should be released since it is fully funded.")

    general_urls = [
        '/',
        '/about/',
        '/research/my-campaigns/',
        '/users/profile/',
    ]
    for u in general_urls:
        test_page(u, user=researcher)

    print("\n--- RESULTS ---")
    print(f"Pages Tested: {len(pages_tested)}")
    print(f"Bugs Found: {len(bugs_found)}")
    for b in bugs_found:
        print(f" - {b}")

if __name__ == '__main__':
    run_tests()
