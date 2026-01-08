import requests
from bs4 import BeautifulSoup
import time
import json
import os
import re
from datetime import datetime
from win10toast import ToastNotifier

class FreelancerTaskBot:
    def __init__(self, min_budget=500, min_hourly_rate=25, check_interval=60):
        """
        Initialize the Freelancer task search bot.
        
        Args:
            min_budget (int): Minimum budget threshold for fixed price projects (default: $500)
            min_hourly_rate (int): Minimum hourly rate threshold (default: $25)
            check_interval (int): Time interval between checks in seconds (default: 60 seconds)
        """
        self.min_budget = min_budget
        self.min_hourly_rate = min_hourly_rate
        self.check_interval = check_interval
        self.projects_file = "projects.json"  # Only file to save all high-budget USD projects
        self.projects = self.load_projects()
        # Get seen job IDs from projects.json
        self.seen_jobs = {p.get('id') for p in self.projects if p.get('id')}
        self.notifier = ToastNotifier()
        self.base_url = "https://www.freelancer.com"
        self.search_url = f"{self.base_url}/jobs/"
        
        # Headers to mimic a browser request
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
        }
    
    def load_projects(self):
        """Load saved projects from JSON file."""
        if os.path.exists(self.projects_file):
            try:
                with open(self.projects_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading projects: {e}")
                return []
        return []
    
    def save_projects(self):
        """Save all high-budget projects to JSON file."""
        try:
            with open(self.projects_file, 'w', encoding='utf-8') as f:
                json.dump(self.projects, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving projects: {e}")
    
    def extract_budget(self, budget_text):
        """
        Extract budget amount from text.
        Handles formats like: $500-$1000, $500+, $500, Fixed Price: $500, etc.
        """
        if not budget_text:
            return 0
        
        # Remove common prefixes and clean text
        budget_text = budget_text.replace('Fixed Price:', '').replace('Hourly:', '').strip()
        budget_text = budget_text.replace('USD', '').replace('$', '').strip()
        
        # Extract numbers - look for the highest number (maximum budget)
        numbers = re.findall(r'(\d+(?:,\d{3})*(?:\.\d{2})?)', budget_text.replace(',', ''))
        
        if not numbers:
            return 0
        
        # Get the maximum number found (for ranges like $500-$1000)
        try:
            budgets = [float(num.replace(',', '')) for num in numbers]
            return max(budgets)
        except:
            try:
                return float(numbers[0].replace(',', ''))
            except:
                return 0
    
    def search_jobs(self):
        """
        Search for jobs on Freelancer using multiple methods.
        
        Returns:
            list: List of job dictionaries
        """
        jobs = []
        
        try:
            # Method 1: Try the main jobs page
            print("Fetching jobs from Freelancer...")
            response = requests.get(self.search_url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Try to find project links - Freelancer uses /projects/ in URLs
            project_links = soup.find_all('a', href=re.compile(r'/projects/[\w-]+/[\w-]+'))
            
            if not project_links:
                # Try alternative pattern
                project_links = soup.find_all('a', href=re.compile(r'/projects/[\w-]+'))
            
            print(f"Found {len(project_links)} project links")
            
            # Extract unique project IDs
            seen_urls = set()
            for link in project_links:
                try:
                    href = link.get('href', '')
                    if not href:
                        continue
                    
                    # Clean URL
                    if href.startswith('/'):
                        full_url = f"{self.base_url}{href}"
                    elif href.startswith('http'):
                        full_url = href
                    else:
                        continue
                    
                    if full_url in seen_urls:
                        continue
                    seen_urls.add(full_url)
                    
                    # Extract project ID from URL
                    # URL format: /projects/project-slug/project-id
                    parts = href.strip('/').split('/')
                    if len(parts) >= 3 and parts[1] == 'projects':
                        project_id = parts[-1]
                    else:
                        # Try to extract from any part
                        project_id = parts[-1] if parts else None
                    
                    if not project_id or project_id in self.seen_jobs:
                        continue
                    
                    # Get title
                    title = link.get_text(strip=True)
                    if not title:
                        # Try to find title in parent elements
                        parent = link.find_parent(['div', 'article', 'li'])
                        if parent:
                            title_elem = parent.find(['h2', 'h3', 'h4', 'span'], class_=lambda x: x and 'title' in str(x).lower())
                            if title_elem:
                                title = title_elem.get_text(strip=True)
                    
                    if not title:
                        title = "Untitled Project"
                    
                    job = {
                        'id': project_id,
                        'title': title,
                        'url': full_url,
                        'budget': 0,  # Will be fetched from detail page
                        'description': '',
                        'found_at': datetime.now().isoformat()
                    }
                    jobs.append(job)
                    
                except Exception as e:
                    print(f"Error processing link: {e}")
                    continue
            
            # If we found jobs, fetch their details
            if jobs:
                print(f"Fetching details for {len(jobs)} jobs...")
                for i, job in enumerate(jobs):
                    try:
                        budget, currency, project_type = self.get_job_details(job['url'])
                        job['budget'] = budget
                        job['currency'] = currency
                        job['project_type'] = project_type
                        
                        if currency == "INR":
                            print(f"  [{i+1}/{len(jobs)}] {job['title'][:50]}... Currency: INR (skipped)")
                        elif currency != "UNKNOWN" and budget > 0:
                            currency_symbol = {"USD": "$", "EUR": "€", "GBP": "£", "AUD": "A$", "CAD": "C$"}.get(currency, currency)
                            print(f"  [{i+1}/{len(jobs)}] {job['title'][:50]}... {currency_symbol}{budget} {currency} ({project_type})")
                        else:
                            print(f"  [{i+1}/{len(jobs)}] {job['title'][:50]}... No budget found")
                        time.sleep(1)  # Be respectful with requests
                    except Exception as e:
                        print(f"  Error fetching details for {job['url']}: {e}")
                        continue
            
        except requests.RequestException as e:
            print(f"Error fetching jobs: {e}")
        except Exception as e:
            print(f"Error parsing jobs: {e}")
            import traceback
            traceback.print_exc()
        
        return jobs
    
    def get_job_details(self, job_url):
        """Fetch detailed information about a job from its detail page. Returns (budget, currency, project_type)."""
        try:
            response = requests.get(job_url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            page_text = soup.get_text()
            
            # Detect project type: hourly or fixed price
            project_type = "fixed"  # Default to fixed price
            if re.search(r'\bhourly\b', page_text, re.IGNORECASE):
                project_type = "hourly"
            elif re.search(r'\bper\s*hour\b', page_text, re.IGNORECASE):
                project_type = "hourly"
            elif re.search(r'\bfixed\s*price\b', page_text, re.IGNORECASE):
                project_type = "fixed"
            
            # Check currency - look for all currency indicators
            currency = "UNKNOWN"
            currency_indicators = {
                'USD': [r'\bUSD\b', r'\$', r'US\s*\$', r'US\s*Dollar'],
                'EUR': [r'\bEUR\b', r'€', r'Euro'],
                'GBP': [r'\bGBP\b', r'£', r'Pound', r'GB\s*Pound'],
                'AUD': [r'\bAUD\b', r'A\$', r'Australian\s*Dollar'],
                'CAD': [r'\bCAD\b', r'C\$', r'Canadian\s*Dollar'],
                'INR': [r'\bINR\b', r'₹', r'Rupee', r'Indian\s*Rupee'],
            }
            
            # Check for currency indicators (check INR first to skip early)
            for curr, patterns in currency_indicators.items():
                for pattern in patterns:
                    if re.search(pattern, page_text, re.IGNORECASE):
                        currency = curr
                        break
                if currency != "UNKNOWN":
                    break
            
            # Skip Indian currency (INR)
            if currency == "INR":
                return 0, "INR", project_type
            
            # If currency is still unknown, try to infer from symbols
            if currency == "UNKNOWN":
                if '$' in page_text:
                    currency = "USD"
                elif '€' in page_text:
                    currency = "EUR"
                elif '£' in page_text:
                    currency = "GBP"
                elif '₹' in page_text:
                    currency = "INR"
                    return 0, "INR", project_type  # Skip INR
            
            # Try multiple methods to find budget/rate
            budget = 0
            
            # Method 1: Look for budget/price in specific elements
            budget_selectors = [
                {'class': lambda x: x and 'budget' in str(x).lower()},
                {'class': lambda x: x and 'price' in str(x).lower()},
                {'class': lambda x: x and 'amount' in str(x).lower()},
                {'class': lambda x: x and 'rate' in str(x).lower()},
                {'data-test': lambda x: x and 'budget' in str(x).lower()},
            ]
            
            for selector in budget_selectors:
                budget_elem = soup.find(['span', 'div', 'p'], selector)
                if budget_elem:
                    budget_text = budget_elem.get_text(strip=True)
                    budget = self.extract_budget(budget_text)
                    if budget > 0:
                        return budget, currency, project_type
            
            # Method 2: Search for budget patterns
            budget_patterns = [
                r'budget[:\s]*(\d+(?:,\d{3})*(?:\.\d{2})?)',
                r'(\d+(?:,\d{3})*)\s*-\s*(\d+(?:,\d{3})*)',  # Range
                r'fixed[:\s]*(\d+(?:,\d{3})*(?:\.\d{2})?)',
                r'price[:\s]*(\d+(?:,\d{3})*(?:\.\d{2})?)',
                r'rate[:\s]*(\d+(?:,\d{3})*(?:\.\d{2})?)',
                r'per\s*hour[:\s]*(\d+(?:,\d{3})*(?:\.\d{2})?)',
                r'hourly[:\s]*(\d+(?:,\d{3})*(?:\.\d{2})?)',
            ]
            
            for pattern in budget_patterns:
                matches = re.findall(pattern, page_text, re.IGNORECASE)
                if matches:
                    if isinstance(matches[0], tuple):
                        # Range found, take the maximum
                        budgets = [float(m.replace(',', '')) for m in matches[0] if m]
                        if budgets:
                            budget = max(budgets)
                    else:
                        budgets = [float(m.replace(',', '')) for m in matches if m]
                        if budgets:
                            budget = max(budgets)
                    
                    if budget > 0:
                        return budget, currency, project_type
            
            # Method 3: Look for currency-specific amounts
            if currency == "USD" and '$' in page_text:
                dollar_amounts = re.findall(r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)', page_text)
                if dollar_amounts:
                    amounts = [float(amt.replace(',', '')) for amt in dollar_amounts]
                    reasonable_amounts = [a for a in amounts if 1 <= a <= 1000000]
                    if reasonable_amounts:
                        budget = max(reasonable_amounts)
                        return budget, currency, project_type
            elif currency == "EUR" and '€' in page_text:
                euro_amounts = re.findall(r'€(\d+(?:,\d{3})*(?:\.\d{2})?)', page_text)
                if euro_amounts:
                    amounts = [float(amt.replace(',', '')) for amt in euro_amounts]
                    reasonable_amounts = [a for a in amounts if 1 <= a <= 1000000]
                    if reasonable_amounts:
                        budget = max(reasonable_amounts)
                        return budget, currency, project_type
            elif currency == "GBP" and '£' in page_text:
                pound_amounts = re.findall(r'£(\d+(?:,\d{3})*(?:\.\d{2})?)', page_text)
                if pound_amounts:
                    amounts = [float(amt.replace(',', '')) for amt in pound_amounts]
                    reasonable_amounts = [a for a in amounts if 1 <= a <= 1000000]
                    if reasonable_amounts:
                        budget = max(reasonable_amounts)
                        return budget, currency, project_type
            
        except Exception as e:
            print(f"Error fetching job details from {job_url}: {e}")
        
        return 0, currency, project_type
    
    def send_notification(self, job):
        """Send desktop notification for a high-budget job."""
        currency_symbol = {"USD": "$", "EUR": "€", "GBP": "£", "AUD": "A$", "CAD": "C$"}.get(job.get('currency', 'USD'), job.get('currency', 'USD'))
        project_type = job.get('project_type', 'fixed')
        type_text = f"/hr" if project_type == "hourly" else ""
        
        title = f"💰 New Project: {currency_symbol}{job['budget']:.0f}{type_text}"
        message = f"{job['title']}\n\n{currency_symbol}{job['budget']:.0f}{type_text} {job.get('currency', 'USD')}"
        
        try:
            # Try to show notification
            self.notifier.show_toast(
                title=title,
                msg=message,
                duration=10,
                threaded=True,
                icon_path=None
            )
            # Wait a bit to ensure notification is sent
            time.sleep(0.5)
        except Exception as e:
            print(f"Error sending notification: {e}")
        
        # Always print to console as backup
        print("\n" + "="*60)
        print(f"🔔 NOTIFICATION: {title}")
        print(f"   Project: {job['title']}")
        print(f"   Budget: {currency_symbol}{job['budget']:.0f}{type_text} {job.get('currency', 'USD')}")
        print(f"   Type: {project_type}")
        print(f"   URL: {job['url']}")
        print(f"   Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("="*60 + "\n")
    
    def add_project(self, job):
        """Add a project to the saved projects list (all currencies except INR)."""
        # Skip INR projects
        if job.get('currency') == 'INR':
            return
        
        project_data = {
            'id': job['id'],
            'title': job['title'],
            'url': job['url'],
            'price': job['budget'],
            'currency': job.get('currency', 'UNKNOWN'),
            'project_type': job.get('project_type', 'fixed'),
            'found_at': job.get('found_at', datetime.now().isoformat()),
            'notified_at': datetime.now().isoformat()
        }
        
        # Check if project already exists
        existing_ids = [p.get('id') for p in self.projects]
        if job['id'] not in existing_ids:
            self.projects.append(project_data)
            self.save_projects()
            # Update seen_jobs set
            self.seen_jobs.add(job['id'])
            currency_symbol = {"USD": "$", "EUR": "€", "GBP": "£", "AUD": "A$", "CAD": "C$"}.get(job.get('currency', ''), job.get('currency', ''))
            print(f"✅ Project saved to {self.projects_file} ({currency_symbol}{job['budget']:.0f} {job.get('currency', '')})")
    
    def check_jobs(self):
        """Check for new high-budget jobs."""
        print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Searching for jobs...")
        
        # Search for jobs
        all_jobs = self.search_jobs()
        
        if not all_jobs:
            print("⚠️  No jobs found. This might be due to:")
            print("   - Website structure changes")
            print("   - Network issues")
            print("   - Rate limiting")
            return 0
        
        new_high_budget_jobs = []
        
        for job in all_jobs:
            job_id = job.get('id')
            
            if not job_id:
                continue
            
            # Skip if already seen (check in projects.json)
            if job_id in self.seen_jobs:
                continue
            
            # Skip INR currency projects
            if job.get('currency') == 'INR':
                self.seen_jobs.add(job_id)  # Mark as seen to avoid re-checking
                continue
            
            # Skip unknown currency
            if job.get('currency') == 'UNKNOWN' or not job.get('currency'):
                self.seen_jobs.add(job_id)
                continue
            
            project_type = job.get('project_type', 'fixed')
            budget = job.get('budget', 0)
            
            # For hourly projects, only accept if rate > min_hourly_rate
            if project_type == 'hourly':
                if budget > self.min_hourly_rate:
                    new_high_budget_jobs.append(job)
                    self.send_notification(job)
                    self.add_project(job)
                else:
                    # Mark as seen if below or equal to threshold
                    self.seen_jobs.add(job_id)
            # For fixed price projects, use min_budget threshold
            else:
                if budget > self.min_budget:
                    new_high_budget_jobs.append(job)
                    self.send_notification(job)
                    self.add_project(job)
                else:
                    # Mark as seen if below or equal to threshold
                    self.seen_jobs.add(job_id)
        
        print(f"\n📊 Summary:")
        print(f"   Total jobs checked: {len(all_jobs)}")
        print(f"   New high-budget jobs (≥${self.min_budget}): {len(new_high_budget_jobs)}")
        
        if new_high_budget_jobs:
            print(f"\n💰 High-budget projects found:")
            for job in new_high_budget_jobs:
                currency_symbol = {"USD": "$", "EUR": "€", "GBP": "£", "AUD": "A$", "CAD": "C$"}.get(job.get('currency', ''), job.get('currency', ''))
                project_type = job.get('project_type', 'fixed')
                type_text = f"/hr" if project_type == "hourly" else ""
                print(f"   - {currency_symbol}{job['budget']:.0f}{type_text} {job.get('currency', '')}: {job['title'][:60]}")
        
        return len(new_high_budget_jobs)
    
    def run(self):
        """Run the bot continuously."""
        print("=" * 60)
        print("Freelancer Task Search Bot")
        print(f"Monitoring for projects:")
        print(f"  - Fixed price: >${self.min_budget} (all currencies except INR)")
        print(f"  - Hourly: >${self.min_hourly_rate}/hour (all currencies except INR)")
        print(f"  - Skipping: INR (Indian Rupee) projects")
        print(f"Check interval: {self.check_interval} seconds ({self.check_interval/60:.1f} minutes)")
        print(f"Projects saved to: {self.projects_file}")
        print("=" * 60)
        print("\nBot is running... Press Ctrl+C to stop.\n")
        
        try:
            while True:
                self.check_jobs()
                print(f"\n⏳ Next check in {self.check_interval} seconds ({self.check_interval/60:.1f} minutes)...\n")
                time.sleep(self.check_interval)
        except KeyboardInterrupt:
            print("\n\n🛑 Bot stopped by user.")
            self.save_projects()
            print("✅ Data saved.")
        except Exception as e:
            print(f"\n❌ Error in main loop: {e}")
            import traceback
            traceback.print_exc()
            self.save_projects()


if __name__ == "__main__":
    # Initialize bot with:
    # - $500 minimum budget for fixed price projects
    # - $25 minimum hourly rate
    # - 60-second check interval
    # You can adjust check_interval (in seconds) - 60 = 1 minute, 300 = 5 minutes
    bot = FreelancerTaskBot(min_budget=500, min_hourly_rate=25, check_interval=60)
    bot.run()
