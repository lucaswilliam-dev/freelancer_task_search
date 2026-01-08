# Freelancer Task Search Bot

A Python bot that monitors Freelancer.com for new job postings and sends desktop notifications when projects over $500 are posted.

## Features

- 🔍 Automatically searches all jobs on Freelancer
- 💰 Filters projects by budget (default: $500+)
- 🔔 Sends Windows desktop notifications for high-budget projects
- 📝 Tracks seen jobs to avoid duplicate notifications
- ⏰ Configurable check interval (default: 5 minutes)
- 🔄 Runs continuously until stopped

## Installation

1. Make sure you have Python 3.7+ installed

2. Install required packages:
```bash
pip install -r requirements.txt
```

Or if you're using the virtual environment:
```bash
venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

Run the bot:
```bash
python freelancer.py
```

The bot will:
- Start monitoring Freelancer for new jobs
- Check every 5 minutes (300 seconds) by default
- Send desktop notifications when projects over $500 are found
- Display job details in the console

To stop the bot, press `Ctrl+C`.

## Configuration

You can customize the bot by editing the `freelancer.py` file:

```python
# Change minimum budget threshold (default: $500)
bot = FreelancerTaskBot(min_budget=500, check_interval=300)

# Change check interval in seconds (default: 300 = 5 minutes)
bot = FreelancerTaskBot(min_budget=500, check_interval=600)  # 10 minutes
```

## How It Works

1. The bot searches Freelancer job listings
2. Extracts job information including title, budget, and URL
3. Filters jobs by budget threshold
4. Sends notifications for new high-budget projects
5. Tracks seen jobs in `seen_jobs.json` to avoid duplicates
6. Repeats the process at specified intervals

## Files

- `freelancer.py` - Main bot script
- `requirements.txt` - Python dependencies
- `seen_jobs.json` - Tracks previously seen jobs (created automatically)

## Notes

- The bot uses web scraping to fetch job listings
- Be respectful with request frequency to avoid being blocked
- Desktop notifications require Windows 10/11
- The bot may need adjustments if Freelancer changes their website structure

## Troubleshooting

If notifications don't appear:
- Make sure you're on Windows 10/11
- Check that `win10toast` is installed correctly
- Try running as administrator

If no jobs are found:
- Check your internet connection
- Freelancer may have changed their website structure
- The bot may need to be updated to match new HTML structure

