import os
import base64
from html import escape as html_escape
from email.message import EmailMessage
from email.utils import parseaddr
import requests
import webbrowser
import threading
import time
from flask import Flask, request, render_template_string
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

app = Flask(__name__)
# Updated scopes: modify/delete + send replies.
SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send',
]
creds = None

REPLY_TEMPLATES = {
    "HIGH": (
        "Hello,\n\n"
        "Thank you for your urgent message. I have reviewed it and will prioritize this immediately.\n\n"
        "Best regards,\n"
        "Your Name"
    ),
    "MEDIUM": (
        "Hello,\n\n"
        "Thank you for your email. I have received your request and will follow up shortly.\n\n"
        "Best regards,\n"
        "Your Name"
    ),
    "LOW": (
        "Hello,\n\n"
        "Thank you for your message. I have noted it and will get back to you when possible.\n\n"
        "Best regards,\n"
        "Your Name"
    ),
}


def default_reply_for_priority(priority):
    return REPLY_TEMPLATES.get(priority, REPLY_TEMPLATES["LOW"])


def build_reply_subject(subject):
    if subject.strip().lower().startswith("re:"):
        return subject
    return f"Re: {subject}"


def send_gmail_reply(service, to_email, subject, body, thread_id=None):
    message = EmailMessage()
    message["To"] = to_email
    message["Subject"] = build_reply_subject(subject)
    message.set_content(body)
    encoded = base64.urlsafe_b64encode(message.as_bytes()).decode()
    payload = {"raw": encoded}
    if thread_id:
        payload["threadId"] = thread_id
    service.users().messages().send(userId='me', body=payload).execute()

@app.route('/')
def index():
    # Beautiful UI Form in the browser instead of the terminal
    return render_template_string("""
    <html>
    <head>
        <title>Email Priority AI</title>
        <style>
            body { font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; background: #e8eaed; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
            .container { background: white; padding: 40px; border-radius: 12px; box-shadow: 0 8px 16px rgba(0,0,0,0.15); text-align: center; max-width: 500px; width: 100%; border-top: 6px solid #1a73e8; }
            input { padding: 12px; font-size: 16px; margin: 20px 0; border: 2px solid #e0e0e0; border-radius: 8px; width: 150px; text-align: center; outline: none; transition: border-color 0.2s; }
            input:focus { border-color: #1a73e8; }
            button { padding: 14px 24px; font-size: 16px; cursor: pointer; background: #1a73e8; color: white; border: none; border-radius: 8px; font-weight: 600; width: 100%; transition: background 0.2s, transform 0.1s; box-shadow: 0 4px 6px rgba(26,115,232,0.3); }
            button:hover { background: #1557b0; }
            button:active { transform: scale(0.98); }
        </style>
    </head>
    <body>
        <div class="container">
            <h2 style="color: #1a73e8; font-size: 32px; margin-top: 0;">Login Successful!</h2>
            <p style="color: #5f6368; font-size: 16px; margin-bottom: 30px;">Your Google account is now securely connected.</p>
            <form action="/scan" method="post">
                <label style="font-size: 18px; color: #3c4043; font-weight: 600;">How many emails would you like to scan?</label><br>
                <input type="number" name="num_emails" value="5" min="1" max="100" required><br>
                <button type="submit">Scan My Emails Now</button>
            </form>
        </div>
    </body>
    </html>
    """)

@app.route('/scan', methods=['POST'])
def scan():
    global creds
    num_emails = int(request.form.get('num_emails', 5))
    
    if not creds:
        return "<h2 style='text-align:center;'>Authentication error. Please restart the Python script.</h2>"
        
    try:
        service = build('gmail', 'v1', credentials=creds)
        results = service.users().messages().list(userId='me', maxResults=num_emails).execute()
        messages = results.get('messages', [])
    except Exception as e:
        return f"<h3>Error connecting to Gmail API:</h3><p>{e}</p>"
    
    # Beautiful CSS for the results page
    html = """
    <html><head><title>Scan Results</title>
    <style>
        body { font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f4f7f6; padding: 40px; color: #202124; margin: 0; }
        .wrapper { max-width: 800px; margin: 0 auto; }
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 30px; }
        .card { background: white; border-radius: 12px; padding: 24px; margin-bottom: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); border-left: 8px solid #ccc; transition: transform 0.2s; cursor: default; }
        .card:hover { transform: translateY(-2px); box-shadow: 0 8px 15px rgba(0,0,0,0.1); }
        .high { border-left-color: #ea4335; }
        .medium { border-left-color: #fbbc04; }
        .low { border-left-color: #34a853; }
        .unknown { border-left-color: #9aa0a6; }
        h3 { margin-top: 0; color: #202124; font-size: 20px; margin-bottom: 6px; }
        .badge { display: inline-block; padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: 700; color: white; margin: 12px 0; letter-spacing: 0.5px; }
        .badge.high { background: #ea4335; }
        .badge.medium { background: #fbbc04; color: #333; }
        .badge.low { background: #34a853; }
        .badge.unknown { background: #9aa0a6; }
        .btn { padding: 12px 24px; background: white; color: #1a73e8; border: 2px solid #1a73e8; text-decoration: none; border-radius: 8px; font-weight: 600; width: fit-content; transition: background 0.2s; }
        .btn:hover { background: #f0f4f8; }
        .reason { background: #f8f9fa; padding: 14px; border-radius: 8px; font-size: 15px; margin-top: 10px; color: #3c4043; border: 1px solid #e8eaed; }
        .delete-btn { margin-top: 10px; padding: 8px 16px; background: #ea4335; color: white; border: none; border-radius: 6px; font-weight: 600; cursor: pointer; font-size: 13px; }
        .delete-btn:hover { background: #c53528; }
        .bulk-section { border-left: 8px solid #5f6368; }
        .bulk-row { margin: 12px 0; display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
        .bulk-btn { padding: 10px 18px; color: white; border: none; border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 14px; }
        .bulk-btn.high { background: #ea4335; }
        .bulk-btn.high:hover { background: #c53528; }
        .bulk-btn.medium { background: #fbbc04; color: #333; }
        .bulk-btn.medium:hover { background: #e2a800; }
        .bulk-btn.low { background: #34a853; }
        .bulk-btn.low:hover { background: #2d8f47; }
        .reply-btn { margin-top: 10px; margin-left: 8px; padding: 8px 16px; background: #1a73e8; color: white; border: none; border-radius: 6px; font-weight: 600; cursor: pointer; font-size: 13px; }
        .reply-btn:hover { background: #1557b0; }
        .reply-box { display: none; margin-top: 12px; background: #f8f9fa; border: 1px solid #e8eaed; border-radius: 8px; padding: 14px; }
        .reply-box textarea { width: 100%; min-height: 180px; resize: vertical; font-family: inherit; font-size: 14px; border: 1px solid #dadce0; border-radius: 6px; padding: 10px; box-sizing: border-box; }
        .send-btn { margin-top: 10px; padding: 10px 18px; background: #34a853; color: white; border: none; border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 14px; }
        .send-btn:hover { background: #2d8f47; }
    </style>
    <script>
        function toggleReplyBox(id) {
            const el = document.getElementById(id);
            if (!el) return;
            el.style.display = (el.style.display === 'block') ? 'none' : 'block';
        }
    </script>
    </head><body>
    <div class="wrapper">
    <div class="top-bar">
        <h2 style="font-size: 32px; margin:0; color:#1a73e8;">Scan Results (__EMAIL_COUNT__ Emails)</h2>
        <a href="/" class="btn">← Scan More</a>
    </div>
    """
    html = html.replace("__EMAIL_COUNT__", str(len(messages)), 1)
    
    if not messages:
        html += "<div class='card'>No messages found in your inbox.</div></div></body></html>"
        return render_template_string(html)

    # IDs grouped by AI label for optional bulk delete (same scan only)
    ids_by_priority = {"HIGH": [], "MEDIUM": [], "LOW": []}

    for message in messages:
        try:
            msg = service.users().messages().get(userId='me', id=message['id']).execute()
            payload = msg['payload']
            headers = payload.get('headers', [])
            subject = "No Subject"
            sender = "Unknown Sender"
            thread_id = msg.get('threadId', '')
            for header in headers:
                if header['name'].lower() == 'subject':
                    subject = header['value']
                elif header['name'].lower() == 'from':
                    sender = header['value']
                    
            snippet = msg.get('snippet', '')
            full_text = f"Subject: {subject}\n\nContent: {snippet}"
            
            # Send to AI Backend for Priority Calculation
            response = requests.post('http://localhost:5000/predict', json={'text': full_text}, timeout=120)
            if response.status_code == 200:
                data = response.json()
                priority_map = {0: "LOW", 1: "MEDIUM", 2: "HIGH"}
                p_label = priority_map.get(data['priority'], "Unknown")
                conf = data['confidence'] * 100
                if p_label in ids_by_priority:
                    ids_by_priority[p_label].append(message['id'])
                sender_email = parseaddr(sender)[1]
                reply_template = default_reply_for_priority(p_label)
                safe_mid = html_escape(message['id'], quote=True)
                safe_subject = html_escape(subject, quote=True)
                safe_priority = html_escape(p_label, quote=True)
                safe_sender = html_escape(sender, quote=True)
                safe_sender_email = html_escape(sender_email, quote=True)
                safe_thread = html_escape(thread_id, quote=True)
                safe_reply = html_escape(reply_template)
                reply_box_id = f"reply-box-{safe_mid}"
                html += f"<div class='card {p_label.lower()}'>"
                html += f"<h3>{safe_subject}</h3>"
                html += f"<p style='color: #5f6368; font-size: 14px; margin: 0;'><b>From:</b> {safe_sender}</p>"
                html += f"<span class='badge {p_label.lower()}'>{p_label} PRIORITY ({conf:.1f}%)</span>"
                html += f"<div class='reason'><strong>AI Reasoning:</strong> {html_escape(data['explanation'])}</div>"
                # Per-email delete option after detection
                html += "<form method='post' action='/delete'>"
                html += f"<input type='hidden' name='message_id' value='{safe_mid}' />"
                html += f"<input type='hidden' name='subject' value='{safe_subject}' />"
                html += f"<input type='hidden' name='priority' value='{safe_priority}' />"
                html += f"<button type='submit' class='delete-btn'>Delete this {p_label} email</button>"
                html += "</form>"
                if sender_email:
                    html += f"<button type='button' class='reply-btn' onclick=\"toggleReplyBox('{reply_box_id}')\">Reply</button>"
                    html += f"<div class='reply-box' id='{reply_box_id}'>"
                    html += f"<p style='margin-top:0; color:#3c4043;'><strong>Editable reply for {safe_priority} priority</strong></p>"
                    html += "<form method='post' action='/send_reply'>"
                    html += f"<input type='hidden' name='to_email' value='{safe_sender_email}' />"
                    html += f"<input type='hidden' name='subject' value='{safe_subject}' />"
                    html += f"<input type='hidden' name='priority' value='{safe_priority}' />"
                    html += f"<input type='hidden' name='thread_id' value='{safe_thread}' />"
                    html += f"<textarea name='reply_body' required>{safe_reply}</textarea>"
                    html += "<br><button type='submit' class='send-btn'>Send this reply</button>"
                    html += "</form></div>"
                else:
                    html += "<p style='color:#c5221f; font-size:13px; margin-top:10px;'>Reply unavailable: sender email address could not be parsed.</p>"
                html += "</div>"
            else:
                html += f"<div class='card unknown'><h3>{subject}</h3><p>Server Error: {response.status_code}.</p></div>"
        except Exception as e:
             html += f"<div class='card unknown'><h3>Email Parse Error</h3><p>Could not process email: {str(e)}</p></div>"

    # Bulk delete: all detected emails of a chosen priority from this scan only
    if any(ids_by_priority.values()):
        html += "<div class='card bulk-section'>"
        html += "<h3>Bulk delete by priority</h3>"
        html += "<p style='color: #5f6368; font-size: 14px; margin-top: 0;'>Deletes every email from <strong>this scan</strong> that was classified as that priority (moves to Trash). Buttons appear only when at least one email has that label.</p>"
        for prio in ("HIGH", "MEDIUM", "LOW"):
            pid_list = ids_by_priority[prio]
            if not pid_list:
                continue
            n = len(pid_list)
            safe_prio = html_escape(prio, quote=True)
            html += "<div class='bulk-row'>"
            html += f"<form method='post' action='/delete_bulk' onsubmit=\"return confirm('Delete all {n} {prio} priority emails from this scan? They will be moved to Trash.');\">"
            html += f"<input type='hidden' name='priority' value='{safe_prio}' />"
            for mid in pid_list:
                html += f"<input type='hidden' name='message_ids' value='{html_escape(mid, quote=True)}' />"
            html += f"<button type='submit' class='bulk-btn {prio.lower()}'>Delete all {prio} ({n} email{'s' if n != 1 else ''})</button>"
            html += "</form></div>"
        html += "<hr style='border:none; border-top:1px solid #e8eaed; margin:18px 0;'>"
        html += "<h3>Bulk send predefined reply by priority</h3>"
        html += "<p style='color: #5f6368; font-size: 14px; margin-top: 0;'>Sends one editable predefined message to every email from <strong>this scan</strong> that matches a priority and has a valid sender email.</p>"
        for prio in ("HIGH", "MEDIUM", "LOW"):
            pid_list = ids_by_priority[prio]
            if not pid_list:
                continue
            priority_messages = []
            for message in messages:
                if message['id'] not in pid_list:
                    continue
                try:
                    msg = service.users().messages().get(userId='me', id=message['id']).execute()
                    payload = msg.get('payload', {})
                    headers = payload.get('headers', [])
                    subject = "No Subject"
                    sender = ""
                    for header in headers:
                        if header['name'].lower() == 'subject':
                            subject = header['value']
                        elif header['name'].lower() == 'from':
                            sender = header['value']
                    sender_email = parseaddr(sender)[1]
                    if not sender_email:
                        continue
                    priority_messages.append({
                        "message_id": message['id'],
                        "thread_id": msg.get('threadId', ''),
                        "to_email": sender_email,
                        "subject": subject,
                    })
                except Exception:
                    continue
            if not priority_messages:
                continue
            n = len(priority_messages)
            default_bulk_reply = html_escape(default_reply_for_priority(prio))
            html += "<div class='bulk-row' style='display:block;'>"
            html += f"<form method='post' action='/send_bulk_reply' onsubmit=\"return confirm('Send predefined reply to all {n} {prio} priority emails from this scan?');\">"
            html += f"<input type='hidden' name='priority' value='{html_escape(prio, quote=True)}' />"
            for item in priority_messages:
                html += f"<input type='hidden' name='thread_ids' value='{html_escape(item['thread_id'], quote=True)}' />"
                html += f"<input type='hidden' name='to_emails' value='{html_escape(item['to_email'], quote=True)}' />"
                html += f"<input type='hidden' name='subjects' value='{html_escape(item['subject'], quote=True)}' />"
            html += f"<textarea name='reply_body' required>{default_bulk_reply}</textarea>"
            html += f"<br><button type='submit' class='send-btn'>Send to all {prio} ({n} email{'s' if n != 1 else ''})</button>"
            html += "</form></div>"
        html += "</div>"

    html += "</div></body></html>"
    return render_template_string(html)


@app.route('/delete', methods=['POST'])
def delete_email():
    """
    Delete a single Gmail message (moves it to Trash) after it has been
    classified, based on the user's explicit choice from the UI.
    """
    global creds
    if not creds:
        return "<h2 style='text-align:center;'>Authentication error. Please restart the Python script.</h2>"

    message_id = request.form.get('message_id')
    subject = request.form.get('subject', 'Unknown subject')
    priority = request.form.get('priority', 'Unknown')

    try:
        service = build('gmail', 'v1', credentials=creds)
        # Use trash(), not delete(): messages.delete is restricted for many accounts;
        # trash() moves to Trash and works with gmail.modify for normal Gmail.
        service.users().messages().trash(userId='me', id=message_id).execute()
        status = "Moved to Trash successfully."
    except Exception as e:
        status = f"Failed to delete this email: {e}"

    # Simple confirmation page with a link back to scanning
    return render_template_string(f"""
    <html>
    <head>
        <title>Email Deleted</title>
        <style>
            body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f4f7f6; display:flex; justify-content:center; align-items:center; height:100vh; margin:0; }}
            .card {{ background:white; padding:30px 40px; border-radius:12px; box-shadow:0 4px 10px rgba(0,0,0,0.08); max-width:480px; text-align:center; }}
            h2 {{ color:#1a73e8; margin-top:0; }}
            p {{ color:#5f6368; font-size:15px; }}
            .btn {{ display:inline-block; margin-top:20px; padding:10px 20px; background:#1a73e8; color:white; border-radius:8px; text-decoration:none; font-weight:600; }}
            .btn:hover {{ background:#1557b0; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h2>Delete Request for {priority} Priority Email</h2>
            <p><strong>Subject:</strong> {subject}</p>
            <p>{status}</p>
            <a href="/" class="btn">← Back to Scanner</a>
        </div>
    </body>
    </html>
    """)


@app.route('/delete_bulk', methods=['POST'])
def delete_bulk():
    """Delete all messages from the form that match one priority (this scan only)."""
    global creds
    if not creds:
        return "<h2 style='text-align:center;'>Authentication error. Please restart the Python script.</h2>"

    priority = request.form.get('priority', '')
    if priority not in ('HIGH', 'MEDIUM', 'LOW'):
        return render_template_string(
            "<p>Invalid request.</p><a href='/'>Back</a>",
        )

    message_ids = request.form.getlist('message_ids')
    if not message_ids:
        return render_template_string(
            "<p>No messages selected.</p><a href='/'>Back</a>",
        )

    deleted = 0
    errors = []
    try:
        service = build('gmail', 'v1', credentials=creds)
        for mid in message_ids:
            try:
                service.users().messages().trash(userId='me', id=mid).execute()
                deleted += 1
            except Exception as e:
                errors.append(str(e))
    except Exception as e:
        return render_template_string(
            f"<p>Failed to connect to Gmail: {html_escape(str(e))}</p><a href='/'>Back</a>",
        )

    err_html = ""
    if errors:
        err_list = "".join(f"<li>{html_escape(err)}</li>" for err in errors[:20])
        more = f" (+{len(errors) - 20} more)" if len(errors) > 20 else ""
        err_html = f"<p><strong>Some deletes failed:</strong></p><ul>{err_list}</ul>{more}"

    return render_template_string(f"""
    <html>
    <head>
        <title>Bulk delete</title>
        <style>
            body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f4f7f6; display:flex; justify-content:center; align-items:center; min-height:100vh; margin:0; padding: 24px; }}
            .card {{ background:white; padding:30px 40px; border-radius:12px; box-shadow:0 4px 10px rgba(0,0,0,0.08); max-width:520px; text-align:left; }}
            h2 {{ color:#1a73e8; margin-top:0; }}
            p {{ color:#5f6368; font-size:15px; }}
            ul {{ color:#5f6368; font-size:14px; }}
            .btn {{ display:inline-block; margin-top:20px; padding:10px 20px; background:#1a73e8; color:white; border-radius:8px; text-decoration:none; font-weight:600; }}
            .btn:hover {{ background:#1557b0; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h2>Bulk delete: {html_escape(priority)}</h2>
            <p>Successfully deleted (moved to Trash): <strong>{deleted}</strong> of {len(message_ids)}.</p>
            {err_html}
            <a href="/" class="btn">← Back to Scanner</a>
        </div>
    </body>
    </html>
    """)


@app.route('/send_reply', methods=['POST'])
def send_reply():
    """Send one editable reply for a single scanned email."""
    global creds
    if not creds:
        return "<h2 style='text-align:center;'>Authentication error. Please restart the Python script.</h2>"

    to_email = request.form.get('to_email', '').strip()
    subject = request.form.get('subject', 'No Subject').strip() or "No Subject"
    priority = request.form.get('priority', 'Unknown')
    thread_id = request.form.get('thread_id', '').strip()
    reply_body = request.form.get('reply_body', '').strip()

    if not to_email or not reply_body:
        return render_template_string("<p>Missing recipient or reply content.</p><a href='/'>Back</a>")

    try:
        service = build('gmail', 'v1', credentials=creds)
        send_gmail_reply(service, to_email=to_email, subject=subject, body=reply_body, thread_id=thread_id)
        status = "Reply sent successfully."
    except Exception as e:
        status = f"Failed to send reply: {e}"

    return render_template_string(f"""
    <html>
    <head>
        <title>Reply Status</title>
        <style>
            body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f4f7f6; display:flex; justify-content:center; align-items:center; height:100vh; margin:0; }}
            .card {{ background:white; padding:30px 40px; border-radius:12px; box-shadow:0 4px 10px rgba(0,0,0,0.08); max-width:520px; text-align:left; }}
            h2 {{ color:#1a73e8; margin-top:0; }}
            p {{ color:#5f6368; font-size:15px; }}
            .btn {{ display:inline-block; margin-top:20px; padding:10px 20px; background:#1a73e8; color:white; border-radius:8px; text-decoration:none; font-weight:600; }}
            .btn:hover {{ background:#1557b0; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h2>Reply for {html_escape(priority)} priority email</h2>
            <p><strong>To:</strong> {html_escape(to_email)}</p>
            <p><strong>Subject:</strong> {html_escape(build_reply_subject(subject))}</p>
            <p>{html_escape(status)}</p>
            <a href="/" class="btn">← Back to Scanner</a>
        </div>
    </body>
    </html>
    """)


@app.route('/send_bulk_reply', methods=['POST'])
def send_bulk_reply():
    """Send an editable predefined reply to all selected messages in one priority group."""
    global creds
    if not creds:
        return "<h2 style='text-align:center;'>Authentication error. Please restart the Python script.</h2>"

    priority = request.form.get('priority', 'Unknown')
    to_emails = request.form.getlist('to_emails')
    subjects = request.form.getlist('subjects')
    thread_ids = request.form.getlist('thread_ids')
    reply_body = request.form.get('reply_body', '').strip()

    if not to_emails or not reply_body:
        return render_template_string("<p>No recipients or message body provided.</p><a href='/'>Back</a>")

    sent = 0
    errors = []
    try:
        service = build('gmail', 'v1', credentials=creds)
        for i, to_email in enumerate(to_emails):
            subj = subjects[i] if i < len(subjects) else "No Subject"
            thread_id = thread_ids[i] if i < len(thread_ids) else ""
            try:
                send_gmail_reply(service, to_email=to_email, subject=subj, body=reply_body, thread_id=thread_id)
                sent += 1
            except Exception as e:
                errors.append(str(e))
    except Exception as e:
        return render_template_string(f"<p>Failed to connect to Gmail: {html_escape(str(e))}</p><a href='/'>Back</a>")

    err_html = ""
    if errors:
        err_list = "".join(f"<li>{html_escape(err)}</li>" for err in errors[:20])
        more = f" (+{len(errors) - 20} more)" if len(errors) > 20 else ""
        err_html = f"<p><strong>Some sends failed:</strong></p><ul>{err_list}</ul>{more}"

    return render_template_string(f"""
    <html>
    <head>
        <title>Bulk reply</title>
        <style>
            body {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f4f7f6; display:flex; justify-content:center; align-items:center; min-height:100vh; margin:0; padding: 24px; }}
            .card {{ background:white; padding:30px 40px; border-radius:12px; box-shadow:0 4px 10px rgba(0,0,0,0.08); max-width:560px; text-align:left; }}
            h2 {{ color:#1a73e8; margin-top:0; }}
            p {{ color:#5f6368; font-size:15px; }}
            ul {{ color:#5f6368; font-size:14px; }}
            .btn {{ display:inline-block; margin-top:20px; padding:10px 20px; background:#1a73e8; color:white; border-radius:8px; text-decoration:none; font-weight:600; }}
            .btn:hover {{ background:#1557b0; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h2>Bulk reply: {html_escape(priority)}</h2>
            <p>Successfully sent: <strong>{sent}</strong> of {len(to_emails)} emails.</p>
            {err_html}
            <a href="/" class="btn">← Back to Scanner</a>
        </div>
    </body>
    </html>
    """)


def start_auth_and_app():
    global creds
    print("\n" + "="*50)
    print("      📧 GMAIL AI PRIORITY CLASSIFIER 📧")
    print("="*50)
    print("\n[OAuth] Verifying Google Login...")
    
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
        
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'):
                print("\n[ERROR] 'credentials.json' not found!")
                os._exit(1)
                
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(
                port=0, 
                success_message="Google Login Successful! Please close this tab. The scanner interface will open momentarily."
            )
            
        with open('token.json', 'w') as token:
            token.write(creds.to_json())

    print("\n[SUCCESS] Login Verified!")
    print("[WEB GUI] Launching Beautiful UI in your browser...")
    
    # Automatically open the new tab after a brief pause
    def open_browser():
        time.sleep(1.5)
        webbrowser.open_new_tab('http://127.0.0.1:5001/')
        
    threading.Thread(target=open_browser).start()
    
    # Run the web UI
    app.run(port=5001, debug=False, use_reloader=False)

if __name__ == '__main__':
    # Silence Flask terminal noise for a clean demo
    import logging
    log = logging.getLogger('werkzeug')
    log.setLevel(logging.ERROR)
    
    try:
        start_auth_and_app()
    except Exception as e:
        print(f"\n[FATAL ERROR] {e}")
