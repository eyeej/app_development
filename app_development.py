import json
import os
import subprocess
import threading
import time
import datetime
from typing import Optional, Tuple
import sqlite3
import shutil
import tempfile
from urllib.parse import quote
from pathlib import Path
from typing import List, Dict, Optional
import threading
from pathlib import Path
import re 
import uuid
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import readline
import schedule

class ChromeService:
    """Service class for interacting with Google Chrome"""

    @staticmethod
    def open_url(url: str, new_tab: bool = True):
        """
        Opens the given URL in Google Chrome, either in a new tab or new window.
        """
        if new_tab:
            script = f'''
            tell application "Google Chrome"
                activate
                tell front window to make new tab with properties {{URL:"{url}"}}
             end tell
            '''
            print(f"[DEBUG] Running AppleScript for Chrome: {script}")
        else:
            script = f'''
            tell application "Google Chrome"
                activate 
                make new window
                set URL of active tab of front window to "{url}"
            end tell
            '''
            print(f"[DEBUG] Running AppleScript for Chrome: {script}")
        result = run_applescript(script)
        if result is None:
            print("❌ AppleScript returned an error.")
        else:
            print("✅ AppleScript executed successfully.")

    @staticmethod
    def compose_gmail(recipient: str, subject: str, body: str):
        """
        Opens Gmail compose window in Chrome with prefilled recipient, subject, and body.
        """
        to_param = quote(recipient)
        sub_param = quote(subject)
        body_param = quote(body)
        url = f"https://mail.google.com/mail/?view=cm&fs=1&to={to_param}&su={sub_param}&body={body_param}"
        ChromeService.open_url(url)

    @staticmethod
    def get_most_visited_sites(limit: int = 10):
        """
        Returns a list of tuple (url, title, visit_count) of the most visit sites.
        """
        history_path = os.path.expanduser("~/Library/Application Support/Google/Chrome/Default/History")
        tmp_file = tempfile.NamedTemporaryFile(delete=False)
        shutil.copy2(history_path, tmp_file.name)
        conn = sqlite3.connect(tmp_file.name)
        cursor = conn.cursor()
        cursor.execute("SELECT url, title, visit_count FROM urls ORDER BY visit_count DESC LIMIT ?", (limit,))
        results = cursor.fetchall()
        conn.close()
        return results
    
def run_applescript(script):
    """Execute Applescript and return the result"""
    process = subprocess.Popen(
        ['osascript', '-e', script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    out, err = process.communicate()
    return out.decode().strip() if not err else None

def multi_line_input(prompt="Enter your text (finish with an empty line): "):
    """Multi-line input with backspace support"""
    print(prompt)
    print("💡 You can now use backspace and arrow keys!")
    
    lines = []
    while True:
        try:
            line = input(f"{len(lines)+1:2d}> ")
            if line == "":
                return "\n".join(lines)
            lines.append(line)
        except KeyboardInterrupt:
            print("\n❌ Cancelled.")
            return ""
        
"""
Service for controlling macOS applications.
"""
class ApplicationService:
    """Service class for all application-related operations"""

    @staticmethod
    def open_application(app_name):
        """
        Opens a macOS application by name using the `open -a` command.
        """
        try:
            subprocess.run(["open", "-a", app_name], check=True)
            print(f"Opened {app_name}.")
        except subprocess.CalledProcessError:
            print(f"Sorry, I couldn't open {app_name}. Make sure it's installed.")

    @staticmethod
    def close_application(app_name):
        """
        Closes a macOS application by name using AppleScript
        """
        script = f'tell application "{app_name}" to quit'
        try:
            subprocess.run(["osascript", "-e", script], check=True)
            print(f"Closed {app_name}.")
        except subprocess.CalledProcessError:
            print(f"Sorry, I couldn't close {app_name}. Make sure it's running.")

    @staticmethod
    def minimize_application(app_name: str) -> bool:
        """
        Minimizes the frontmost window of a macOS application by simulating ⌘M.
        Returns True on success, False otherwise.
        """
        lines = [
            f'tell application "{app_name}" to activate',
            'delay 0.1',
            'tell application "System Events"',
            '    keystroke "m" using {{command down}}',
            'end tell'
        ]
        cmd = ["osascript"]
        for line in lines:
            cmd += ["-e", line]

        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
            return True
        except subprocess.CalledProcessError:
            return False
    
"""
Service for document operations.
"""

# --- DocumentService for document operations ---
class DocumentService:
    def create_document(self, content, file_path):
        """Create a document with the given content and save it to file_path"""
        # Create a full path if only a filename is given
        if not os.path.isabs(file_path):
            desktop_path = os.path.expanduser("~/Desktop")
            file_path = os.path.join(desktop_path, file_path)

        # Ensure the directory exists 
        dir_name = os.path.dirname(file_path)
        if not os.path.exists(dir_name):
            os.makedirs(dir_name)

        # Create the document with TextEdit
        script = f'''
        tell application "TextEdit"
            activate
            make new document with properties {{text:"{content}"}}
            save document 1 in "{file_path}"
            close document 1
        end tell
        '''
        run_applescript(script)
        return file_path


    def open_textedit_note(self, content: str):
        """
        Opens a new TextEdit document window with the given content (without saving).
        """
        # Escape quotes in content
        safe_content = content.replace('"', '\\"')
        script = f'''
        tell application "TextEdit"
            activate
            make new document with properties {{text:"{safe_content}"}}
        end tell
        '''
        run_applescript(script)
        return

# --- PagesService for Apple Pages note creation and comments ---
class PagesService:
    """Service for creating and commenting in Apple Pages via AppleScript."""

    @staticmethod
    def create_pages_document(content: str, file_path: Optional[str] = None):
        """
        Opens Pages, creates a new document, inserts content, and optionally saves it.
        If file_path is provided, saves the document to that path.
        """
        # Escape quotes
        safe_content = content.replace('"', '\\"')
        # Build AppleScript lines
        save_line = f'save newDoc in POSIX file "{file_path}"' if file_path else ""
        script_lines = [
            'tell application "Pages"',
            '    activate',
            '    set newDoc to make new document with properties {document template:template "Blank"}',
            f'    tell body text of newDoc to set its content to "{safe_content}"',
            f'    {save_line}' if save_line else '    ',
            'end tell'
        ]
        script = "\n".join(script_lines)
        run_applescript(script)
        return file_path


    @staticmethod
    def add_pages_comment(comment: str, paragraph_index: int = 1):
        """
        Adds a comment to the specified paragraph (1-based) of the frontmost Pages document.
        """
        safe_comment = comment.replace('"', '\\"')
        script = f'''
        tell application "Pages"
            activate
            tell document 1
                tell body text
                    set theComment to make new comment at after paragraph {paragraph_index} with properties {{text:"{safe_comment}"}}
                end tell
            end tell
        end tell
        '''
        run_applescript(script)

# --- StickyService for Stickies note creation ---
class StickyService:
    """Service for creating Stickies notes on macOS."""

    @staticmethod
    def create_sticky(content: str):
        """
        Opens Stickies and creates a new note with the given content.
        """
        # Escape quotes in content
        safe_content = content.replace('"', '\\"')
        script = f'''
        tell application "Stickies"
            activate
            set newNote to make new note at the front
            set the text of newNote to "{safe_content}"
        end tell
        '''
        run_applescript(script)

"""
Service for email operations
"""

# --- EmailService for email operations ---
class EmailService:
    """Service class for all email related operations"""

    @staticmethod
    def send_email(recipient, subject, body, attachment_path=None):
        """Create and send an email with optional attachment using Mail.app"""
        attachment_script = f'make new attachment with properties {{file name:"{attachment_path}"}} at after the last paragraph' if attachment_path else ''
        script = f'''
        tell application "Mail"
        activate
        set newMessage to make new outgoing message with properties {{visible:true, subject:"{subject}", content:"{body}"}}
        tell newMessage
            make new to recipient at end of to recipients with properties {{address:"{recipient}"}}
            {attachment_script}
            send
        end tell
        end tell
        '''
        return run_applescript(script)

# --- NoteService for note-taking functionality ---
class NoteService:
    """Service for note-taking within the assistant."""
    NOTES_PATH = os.path.expanduser("~/.ai_assistant_notes.json")

    @staticmethod
    def load_notes():
        if os.path.exists(NoteService.NOTES_PATH):
            try:
                with open(NoteService.NOTES_PATH, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []

    @staticmethod
    def save_notes(notes):
        with open(NoteService.NOTES_PATH, "w") as f:
            json.dump(notes, f, indent=2)

    @staticmethod
    def add_note(content: str):
        from datetime import datetime as _dt
        notes = NoteService.load_notes()
        timestamp = _dt.now().isoformat()
        notes.append({"timestamp": timestamp, "content": content})
        NoteService.save_notes(notes)

# --- TimerService for productivity timers ---
@dataclass
class TimerSession:
    """Represents a timer session with productivity tracking"""
    id: str
    name: str
    duration_minutes: int
    start_time: str
    end_time: Optional[str] = None
    timer_type: str = "focus"  # "focus", "break", "pomodoro", "custom"
    completed: bool = False
    notes: Optional[str] = None
    reminder_message: Optional[str] = None

class TimerService:
    """Service for productivity timers with reminder integration"""
    
    TIMER_DATA_PATH = Path.home() / ".ai_assistant_timers.json"
    
    def __init__(self):
        self.active_timers: Dict[str, threading.Timer] = {}
        self.timer_sessions: List[TimerSession] = []
        self.load_timer_history()
        
    def load_timer_history(self):
        """Load previous timer sessions"""
        if self.TIMER_DATA_PATH.exists():
            try:
                with open(self.TIMER_DATA_PATH, 'r') as f:
                    data = json.load(f)
                    self.timer_sessions = [TimerSession(**session) for session in data]
            except (json.JSONDecodeError, IOError):
                self.timer_sessions = []
    
    def save_timer_history(self):
        """Save timer sessions to disk"""
        with open(self.TIMER_DATA_PATH, 'w') as f:
            sessions_data = [asdict(session) for session in self.timer_sessions]
            json.dump(sessions_data, f, indent=2)
    
    def start_focus_timer(self, minutes: int, name: str = "Focus Session", 
                         reminder_message: Optional[str] = None) -> str:
        """Start a productivity focus timer"""
        timer_id = f"timer_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Create timer session record
        session = TimerSession(
            id=timer_id,
            name=name,
            duration_minutes=minutes,
            start_time=datetime.now().isoformat(),
            timer_type="focus",
            reminder_message=reminder_message
        )
        self.timer_sessions.append(session)
        
        # Create the actual timer
        timer = threading.Timer(minutes * 60, self._timer_completed, args=[timer_id])
        self.active_timers[timer_id] = timer
        timer.start()
        
        print(f"⏰ Focus timer '{name}' started for {minutes} minutes")
        if reminder_message:
            print(f"📝 Will remind you: {reminder_message}")
        
        self.save_timer_history()
        return timer_id
    
    def start_pomodoro_session(self, work_minutes: int = 25, break_minutes: int = 5, 
                              cycles: int = 4) -> str:
        """Start a full Pomodoro session (work + break cycles)"""
        session_id = f"pomodoro_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        print(f"🍅 Starting Pomodoro session: {cycles} cycles of {work_minutes}min work + {break_minutes}min break")
        
        # Start first work session
        timer_id = self.start_focus_timer(
            work_minutes, 
            f"Pomodoro Work Session 1/{cycles}",
            f"Work session complete! Time for a {break_minutes}-minute break."
        )
        
        # Schedule the break and subsequent sessions
        self._schedule_pomodoro_cycle(session_id, work_minutes, break_minutes, cycles, 1)
        return session_id
    
    def _schedule_pomodoro_cycle(self, session_id: str, work_min: int, break_min: int, 
                                total_cycles: int, current_cycle: int):
        """Schedule the next phase of a Pomodoro session"""
        def next_phase():
            if current_cycle < total_cycles:
                # Start break
                break_timer_id = self.start_focus_timer(
                    break_min,
                    f"Pomodoro Break {current_cycle}/{total_cycles}",
                    "Break over! Ready for the next work session?"
                )
                
                # Schedule next work session after break
                if current_cycle < total_cycles:
                    threading.Timer(
                        break_min * 60,
                        lambda: self.start_focus_timer(
                            work_min,
                            f"Pomodoro Work Session {current_cycle + 1}/{total_cycles}",
                            f"Work session complete! Session {current_cycle + 1} of {total_cycles} done."
                        )
                    ).start()
                    
                    # Schedule next cycle
                    threading.Timer(
                        (break_min + work_min) * 60,
                        lambda: self._schedule_pomodoro_cycle(
                            session_id, work_min, break_min, total_cycles, current_cycle + 1
                        )
                    ).start()
            else:
                self._show_notification(
                    "Pomodoro Session Complete! 🎉",
                    f"Completed {total_cycles} cycles. Great work!"
                )
        
        # Schedule the next phase
        threading.Timer(work_min * 60, next_phase).start()
    
    def start_custom_timer(self, minutes: int, message: str, 
                          create_reminder: bool = False) -> str:
        """Start a custom timer with optional macOS reminder creation"""
        timer_id = self.start_focus_timer(minutes, "Custom Timer", message)
        
        if create_reminder:
            # Create a macOS reminder for this timer
            reminder_time = datetime.now() + timedelta(minutes=minutes)
            self._create_macos_reminder(
                f"Timer Alert: {message}",
                f"Your {minutes}-minute timer has completed.\n\n{message}",
                reminder_time
            )
        
        return timer_id
    
    def _timer_completed(self, timer_id: str):
        """Handle timer completion"""
        # Find the session
        session = next((s for s in self.timer_sessions if s.id == timer_id), None)
        if session:
            session.end_time = datetime.now().isoformat()
            session.completed = True
            
            # Show notification
            message = session.reminder_message or f"Timer '{session.name}' completed!"
            self._show_notification("Timer Complete! ⏰", message)
            
            # Remove from active timers
            if timer_id in self.active_timers:
                del self.active_timers[timer_id]
            
            self.save_timer_history()
            
            # Log completion
            print(f"✅ Timer '{session.name}' completed at {datetime.now().strftime('%H:%M:%S')}")
    
    def _show_notification(self, title: str, message: str):
        """Show macOS notification"""
        script = f'''
        display notification "{message}" with title "{title}" sound name "Glass"
        '''
        try:
            subprocess.run(["osascript", "-e", script], check=True)
        except subprocess.CalledProcessError:
            print(f"🔔 {title}: {message}")
    
    def _create_macos_reminder(self, title: str, body: str, reminder_time: datetime):
        """Create a macOS Reminder"""
        date_str = reminder_time.strftime("%A, %B %d, %Y at %H:%M:%S")
        script = f'''
        tell application "Reminders"
          tell list "Reminders"
            make new reminder with properties {{
              name:"{title}",
              body:"{body}",
              remind me date:date "{date_str}"
            }}
          end tell
        end tell
        '''
        try:
            subprocess.run(["osascript", "-e", script], check=True)
            print(f"📅 macOS Reminder created for {date_str}")
        except subprocess.CalledProcessError:
            print("❌ Could not create macOS reminder")
    
    def cancel_timer(self, timer_id: str) -> bool:
        """Cancel an active timer"""
        if timer_id in self.active_timers:
            self.active_timers[timer_id].cancel()
            del self.active_timers[timer_id]
            
            # Update session record
            session = next((s for s in self.timer_sessions if s.id == timer_id), None)
            if session:
                session.end_time = datetime.now().isoformat()
                session.completed = False
                self.save_timer_history()
            
            print(f"❌ Timer {timer_id} cancelled")
            return True
        return False
    
    def list_active_timers(self) -> List[str]:
        """List all currently active timers"""
        return list(self.active_timers.keys())
    
    def get_timer_status(self, timer_id: str) -> Optional[Dict]:
        """Get status of a specific timer"""
        session = next((s for s in self.timer_sessions if s.id == timer_id), None)
        if session and timer_id in self.active_timers:
            start_time = datetime.fromisoformat(session.start_time)
            elapsed = datetime.now() - start_time
            remaining = timedelta(minutes=session.duration_minutes) - elapsed
            
            return {
                "name": session.name,
                "elapsed_minutes": elapsed.total_seconds() / 60,
                "remaining_minutes": remaining.total_seconds() / 60,
                "type": session.timer_type
            }
        return None
    
    def get_productivity_stats(self, days: int = 7) -> Dict:
        """Get productivity statistics for the last N days"""
        cutoff_date = datetime.now() - timedelta(days=days)
        recent_sessions = [
            s for s in self.timer_sessions 
            if s.completed and datetime.fromisoformat(s.start_time) > cutoff_date
        ]
        
        total_minutes = sum(s.duration_minutes for s in recent_sessions)
        focus_sessions = [s for s in recent_sessions if s.timer_type == "focus"]
        pomodoro_sessions = [s for s in recent_sessions if s.timer_type == "pomodoro"]
        
        return {
            "total_sessions": len(recent_sessions),
            "total_focus_time_minutes": total_minutes,
            "total_focus_time_hours": round(total_minutes / 60, 1),
            "focus_sessions": len(focus_sessions),
            "pomodoro_sessions": len(pomodoro_sessions),
            "average_session_length": round(total_minutes / len(recent_sessions), 1) if recent_sessions else 0,
            "days_analyzed": days
        }
    
# Integration functions for your existing codebase
def setup_enhanced_reminders():
    """Initialize the enhanced reminder service"""
    global enhanced_reminder_service
    enhanced_reminder_service = EnhancedReminderService()
    return enhanced_reminder_service

def parse_and_set_reminder(command: str) -> str:
    """Parse a natural language reminder command and set appropriate reminder"""
    parsed = enhanced_reminder_service.parse_reminder_command(command)
    
    if parsed["type"] == "hourly":
        return enhanced_reminder_service.add_hourly_reminder(parsed["message"])
    
    elif parsed["type"] == "daily":
        return enhanced_reminder_service.add_daily_reminder(
            parsed["message"], 
            parsed.get("time", "07:00")
        )
    
    elif parsed["type"] == "custom":
        return enhanced_reminder_service.add_custom_interval_reminder(
            parsed["message"], 
            parsed["interval"]
        )
    
    else:
        print(f"❌ Could not parse reminder command: {command}")
        print("Try commands like:")
        print("- 'remind me to drink water every hour'")
        print("- 'remind me to take vitamins daily at 7am'")
        print("- 'remind me to stretch every 30 minutes'")
        return None

# Global timer service instance
timer_service = TimerService()

# Global aliases for easy access
start_focus_timer = timer_service.start_focus_timer
start_pomodoro = timer_service.start_pomodoro_session
start_custom_timer = timer_service.start_custom_timer
cancel_timer = timer_service.cancel_timer
list_active_timers = timer_service.list_active_timers
get_timer_status = timer_service.get_timer_status
get_productivity_stats = timer_service.get_productivity_stats


# --- AnnotationService for text annotation functionality ---

@dataclass
class Annotation:
    """Represents an annotation/comment attached to text"""
    id: str
    text: str
    highlight: str  # The text being commented on
    position: int  # Character position in document
    created_at: str
    author: str
    document_type: str  # "chat", "textedit", "pages", etc.
    reminder: Optional[Dict[str, str]] = None  # {"datetime": "ISO format", "message": "reminder text"}

class AnnotationService:
    """Service for managing text annotations with reminder functionality"""
    
    ANNOTATIONS_PATH = Path.home() / ".ai_assistant_annotations"
    
    def __init__(self):
        self.ANNOTATIONS_PATH.mkdir(exist_ok=True)
        self.annotations: Dict[str, List[Annotation]] = {}
        self.reminder_thread = None
        self.running = False
        self.load_all_annotations()
        
    def load_all_annotations(self):
        """Load all saved annotations from storage"""
        for file_path in self.ANNOTATIONS_PATH.glob("*.json"):
            doc_id = file_path.stem
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    self.annotations[doc_id] = [Annotation(**ann_data) for ann_data in data]
            except (json.JSONDecodeError, IOError):
                continue
    
    def save_annotations(self, document_id: str):
        """Save annotations for a specific document"""
        file_path = self.ANNOTATIONS_PATH / f"{document_id}.json"
        annotations_data = [asdict(ann) for ann in self.annotations.get(document_id, [])]
        with open(file_path, 'w') as f:
            json.dump(annotations_data, f, indent=2)
    
    def add_annotation(self, document_id: str, text: str, highlight: str, 
                      position: int, author: str, document_type: str,
                      reminder: Optional[Dict[str, str]] = None) -> Annotation:
        """Add a new annotation to a document"""
        annotation = Annotation(
            id=str(uuid.uuid4()),
            text=text,
            highlight=highlight,
            position=position,
            created_at=datetime.now().isoformat(),
            author=author,
            document_type=document_type,
            reminder=reminder
        )
        
        if document_id not in self.annotations:
            self.annotations[document_id] = []
        
        self.annotations[document_id].append(annotation)
        self.save_annotations(document_id)
        
        return annotation
    
    def get_annotations(self, document_id: str) -> List[Annotation]:
        """Get all annotations for a document"""
        return self.annotations.get(document_id, [])
    
    def delete_annotation(self, document_id: str, annotation_id: str) -> bool:
        """Delete a specific annotation"""
        if document_id in self.annotations:
            self.annotations[document_id] = [a for a in self.annotations[document_id] if a.id != annotation_id]
            self.save_annotations(document_id)
            return True
        return False
    
    def update_annotation(self, document_id: str, annotation_id: str, new_text: str) -> bool:
        """Update the text of an existing annotation"""
        if document_id in self.annotations:
            for ann in self.annotations[document_id]:
                if ann.id == annotation_id:
                    ann.text = new_text
                    self.save_annotations(document_id)
                    return True
        return False
    
    def set_annotation_reminder(self, document_id: str, annotation_id: str, 
                               reminder_datetime: datetime, message: str) -> bool:
        """Set a reminder for a specific annotation"""
        if document_id in self.annotations:
            for ann in self.annotations[document_id]:
                if ann.id == annotation_id:
                    ann.reminder = {
                        "datetime": reminder_datetime.isoformat(),
                        "message": message
                    }
                    self.save_annotations(document_id)
                    # Also create a macOS Reminder
                    self._create_macos_reminder(document_id, ann, reminder_datetime, message)
                    return True
        return False
    
    def _create_macos_reminder(self, document_id: str, annotation: Annotation, 
                              reminder_datetime: datetime, message: str):
        """Create a macOS Reminder for the annotation"""
        title = f"Review annotation in {annotation.document_type}: {document_id}"
        body = f"{message}\n\nAnnotation: {annotation.text}\nHighlighted: {annotation.highlight}"
        
        # Use the existing schedule_comment_reminder function format
        date_str = reminder_datetime.strftime("%A, %B %d, %Y at %H:%M:%S")
        script = f'''
        tell application "Reminders"
          tell list "Reminders"
            make new reminder with properties {{
              name:"{title}",
              body:"{body}",
              remind me date:date "{date_str}"
            }}
          end tell
        end tell
        '''
        try:
            run_applescript(script)
            print(f"⏰ Reminder set for {date_str}.")
        except Exception as e:
            print(f"❌ Could not create macOS reminder: {e}")
    
    def list_all_annotations(self) -> Dict[str, List[Annotation]]:
        """List all annotations across all documents"""
        return self.annotations
    
    def search_annotations(self, keyword: str) -> List[tuple]:
        """Search annotations by keyword"""
        results = []
        for doc_id, annotations in self.annotations.items():
            for ann in annotations:
                if keyword.lower() in ann.text.lower() or keyword.lower() in ann.highlight.lower():
                    results.append((doc_id, ann))
        return results

# Helper function to display annotations in terminal
def display_annotations(annotations: List[Annotation], document_id: str = None):
    """Display annotations in a readable format"""
    if not annotations:
        print("No annotations found.")
        return
    
    if document_id:
        print(f"\n=== Annotations for '{document_id}' ===")
    
    for i, ann in enumerate(annotations, 1):
        print(f"\n[{i}] {ann.text}")
        print(f"    Highlighted: '{ann.highlight}'")
        print(f"    Author: {ann.author} | Created: {ann.created_at}")
        print(f"    Type: {ann.document_type}")
        if ann.reminder:
            print(f"    ⏰ Reminder: {ann.reminder['message']} at {ann.reminder['datetime']}")

# --- Global Aliases for Service Methods ---
open_application     = ApplicationService.open_application
close_application    = ApplicationService.close_application
minimize_application = ApplicationService.minimize_application
create_document      = DocumentService().create_document
open_textedit_note   = DocumentService().open_textedit_note
create_sticky        = StickyService.create_sticky
send_email           = EmailService.send_email
open_chrome_url      = ChromeService.open_url
get_most_visited_sites = ChromeService.get_most_visited_sites
add_note = NoteService.add_note
get_notes = NoteService.load_notes
create_pages_document = PagesService.create_pages_document
add_pages_comment   = PagesService.add_pages_comment

def create_and_send_document(start_with_email=False):
    """
    Interactive function for both document creation and email sending.
    The parameter determines which workflow to start with:
     False: Draft document first, then email (default)
     True: Compose email first, then create/attach document
    """
    recipient = None
    subject = None
    email_body = None
    file_path = None

    if start_with_email:
        # Email-first workflow
        print("=== Compose Email First ===")
        recipient = input("Enter recipient email address: ").strip()
        subject = input("Enter email subject: ").strip()
        email_body = multi_line_input("Enter email body (finish with an empty line):")

    print("\n=== Now Create Document to Attach ===")
    content = multi_line_input("Enter the content for your document (finish with an empty line):")
    timestamp = datetime.now().strftime("%d%m%Y_%H%M%S")
    default_filename = f"Document_{timestamp}.txt"
    filename = input(f"Enter filename (default: {default_filename}): ").strip()
    if not filename:
        filename = default_filename

    # Create the document
    file_path = create_document(content, filename)
    print(f"Document created and saved to: {file_path}")

    if not start_with_email:
        print("\n=== Now Send Email with Document ===")
        recipient = input("Enter recipient email address: ").strip()
        subject = input("Enter email subject: ").strip()
    if not subject:
        subject = f"Document: {os.path.basename(file_path)}"

    email_body = input("Enter email body (or press Enter for default): ").strip()
    if not email_body:
        email_body = f"Please find attached the document created on {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}."

    print("Sending email...")
    send_email(recipient, subject, email_body, file_path)
    print("✅ Email sent with document attached!")
    return file_path

def draft_document_and_email(content=None, recipient=None): 
    """
    Interactive function to draft a document and email it.
    If content or recpient is not provided, it will prompt for them.
    """
    if content is None:
        content = multi_line_input("Enter the content for your document (finish with an empty line):")
    
    # Generate a stimestamped filename 
    timestamp = datetime.now().strftime("%d%m%Y_%H%M%S")
    default_filename = f"Document_{timestamp}.txt"

    filename = input(f"Enter filename (default: {default_filename}): ").strip()
    if not filename:
        filename = default_filename
    
    # Create the document
    file_path =create_document(content, filename)
    print(f"Document created and saved to: {file_path}")

    # Prepare email
    if recipient is None:
        recipient = input("Enter recipient email address: ").strip()
    
    subject = input("Enter email subject: ").strip()
    if not subject:
        subject = f"Document: {os.path.basename(file_path)}"
    
    email_body = input("Enter email body (or press Enter for default): ").strip()
    if not email_body:
        email_body = f"Please find attached the document create on {datetime.now().strftime('%d%m%Y_%H:%M:%S')}."

    # Send the email
    print("Sending email...")
    send_email(recipient, subject, email_body, file_path)
    print("Email sent!")

    return file_path 

    # comment_service.py

        # ——— CONFIG ———
COMMENTS_FILE = Path.home() / ".ai_assistant_comments.json"
REMINDERS_LIST = "Reminders"  # change if you use a different list in macOS Reminders

    # ——— HELPERS ———

def _load_comments() -> List[Dict]:
    if COMMENTS_FILE.exists():
        try:
            return json.loads(COMMENTS_FILE.read_text())
        except json.JSONDecodeError:
            pass
    return []

def _save_comments(comments: List[Dict]):
    COMMENTS_FILE.parent.mkdir(exist_ok=True)
    COMMENTS_FILE.write_text(json.dumps(comments, indent=2))

def _run_applescript(script: str):
    """Run a piece of AppleScript via osascript."""
    completed = subprocess.run(["osascript", "-e", script],
                               stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.decode().strip())
    return completed.stdout.decode().strip()

# ——— API ———

def add_comment(context: str, comment: str) -> int:
    """
    Attach a comment to a given context string.
    Returns the newly assigned comment_id.
    """
    comments = _load_comments()
    new_id = (max((c["id"] for c in comments), default=0) + 1)
    entry = {
        "id": new_id,
        "timestamp": datetime.now().isoformat(),
        "context": context,
        "comment": comment,
    }
    comments.append(entry)
    _save_comments(comments)
    print(f"✅ Comment #{new_id} saved.")
    return new_id

def list_comments(context_filter: Optional[str] = None) -> List[Dict]:
    """
    List all comments, optionally filtering by substring in context.
    """
    comments = _load_comments()
    if context_filter:
        comments = [c for c in comments if context_filter in c["context"]]
    return comments

def schedule_comment_reminder(comment_id: int, remind_at: datetime):
    """
    Create a macOS Reminder that will fire at remind_at,
    pointing you back to the comment.
    """
    comments = _load_comments()
    entry = next((c for c in comments if c["id"] == comment_id), None)
    if not entry:
        raise ValueError(f"No comment with id {comment_id!r}")
    
    title = f"Review comment #{comment_id}"
    body = f"{entry['comment']}\n\nContext: {entry['context']}"
    # AppleScript date format: "Friday, May 23, 2025 at 14:30:00"
    date_str = remind_at.strftime("%A, %B %d, %Y at %H:%M:%S")
    script = f'''
    tell application "Reminders"
      tell list "{REMINDERS_LIST}"
        make new reminder with properties {{
          name:"{title}",
          body:"{body}",
          remind me date:date "{date_str}"
        }}
      end tell
    end tell
    '''
    _run_applescript(script)
    print(f"⏰ Reminder set for {date_str}.")
    
# New function for interactive email composition without requiring a document
def compose_email():
    """
    Interactive email composition using Gmail in Chrome without requiring an attachment.
    """
    recipient = input("Enter recipient email address: ").strip()
    subject = input("Enter email subject: ").strip()
    body = multi_line_input("Enter email body (finish with an empty line):")
    ChromeService.compose_gmail(recipient, subject, body)
    return
    
def main():
    personalization = AIAssistantProfile()
    existing = personalization.load_profile()

    if existing and existing.get("personal_info", {}).get("name"):
        print("Profile already loaded. Skipping setup.")
        user_profile = existing
    else:
        user_profile = personalization.run_personalization_process()
        personalization.save_profile()
        input("🔔 Ready? Press Enter to launch your assistant…")
        
    interactive_assistant(user_profile)

class AIAssistantProfile:
    def __init__(self):
        self.profile_path = os.path.expanduser("~/.ai_assistant_profile.json")
        existing = self.load_profile()
        if existing:
            self.user_profile = existing
        else:
            self.user_profile = {
                "personal_info": {},
                "professional_background": {},
                "learning_preferences": {},
                "communication_style": {},
                "specific_needs": {},
                "primary_use_cases": None
            }
    
    def load_profile(self):
        """Return Files, or none if not valid item exists"""
        if os.path.exists(self.profile_path):
            try:
                with open(self.profile_path, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return None 
        
    def collect_personal_information(self):
        """Collect basic personal information"""
        print("===Personal Information ===")
        self.user_profile["personal_info"]["name"] = input("What is your full name?")

        while True:
            age = input("What is your age?) (enter a number)\n")
            try:
                self.user_profile["personal_info"]["age"] = int(age)
                break
            except ValueError:
                print("Please enter a valid number for age.")
        self.user_profile["personal_info"]["primary_language"] = input("What is your primary language? ")

        print("\nSelect your primary role:")
        roles = ["Student", "Professional", "Entrepreneur", "Researcher", "Other"]
        for i, role in enumerate(roles, 1):
            print(f"{i}.{role}")
        
        while True:
            try:
                role_choice = int(input("Enter the number of your primary role:"))
                if 1 <= role_choice <= len(roles):
                    self.user_profile["personal_info"]["primary_role"] = roles[role_choice - 1]
                    break
                else:
                    print("Invalid selection. Please try again.")
            except ValueError:
                print("Please enter a valid number.")

    def explore_professional_background(self):
        """Dive into professional and educational background"""
        print("=== Professional Background===")
        self.user_profile["professional_background"]["field"] = input ("What is your primary field or area of experitse? ")

        education_levels = ["High School", "Diploma", "Bachelors Degree", "Masters Degree", "PhD", "Online Certifications", "Other"]    
        # Other should include any self taught skills that can be applied to the role
        print("\nSelect your highest level of education:")
        for i, level in enumerate(education_levels, 1):
            print(f"{i}.{level}")
        
        while True:
            try:
                edu_choice = int(input("Enter the number of your education level: "))
                if 1 <= edu_choice <= len(education_levels):
                    self.user_profile["professional_background"]["education_level"] = education_levels[edu_choice - 1]
                    break
                else:
                    print("Invalid selection. Please try again.")
            except ValueError:
                print("Please enter a valid number.")

        self.user_profile["professional_background"]["current_goals"] = input ("What are your primary professional or learning objectives")

    def learning_preferences(self):
        """Establishing Learning Preference"""
        print("=== Learning Preferences ===")
        self.user_profile["learning_preferences"]["style"] = input ("What is your preferred method of learning? ")

        learning_styles = ["Visual", "Auditory", "Reading/Writing", "Kinesthetic", "Mixed"]
        print("Select your learning style:")
        for i, style in enumerate(learning_styles, 1):
            print(f"{i}.{style}")

        while True:
            try: 
                style_choice = int(input("Enter the number of your preferred learning style: "))
                if 1 <= style_choice <= len(learning_styles):
                    self.user_profile["learning_preferences"]["learning_style"] = learning_styles[style_choice - 1]
                    break
                else:
                    print("Invalid selection. Please try again.")
            except ValueError:
                print("Please enter a valid number.")
                
    def communication_style(self):
        """Preferred Communication Style"""
        print("=== Communication Style====")

        communication_depth =["Brief", "Detailed", "Expert Level"]
        print("\nSelect your preferred communication_depth:")
        for i, depth in enumerate(communication_depth, 1):
            print(f"{i}.{depth}")
        
        while True:
            try:
                depth_choice = int(input("Enter the number of your preferred communication depth:")) 
                if 1 <= depth_choice <= len(communication_depth):
                    self.user_profile["communication_style"]["depth"] = communication_depth [depth_choice - 1]
                    break
                else:
                    print("Invalid selection. Please try again.")
            except ValueError:
                print("please enter a valid number.")

    def identify_specific_needs(self):
        """Capture specific user requirements and interests"""
        print("=== Specific Needs and Interests ===")
        business_use_cases = ["Professional Development", "Academic Research", "Creative Writing", "Technical Problem Solving", "Language Learning", "Personal Productivity", "Other"]
        
        # Capture detailed additional requirements using multi-line input
        self.user_profile["specific_needs"]["Additional requirements"] = multi_line_input( # type: ignore
            "\nAny specific requirements or preferences for the AI assistant? "
        )
        
        print("\nSelect your primary use cases for this AI Assistant:")
        for i, use_case in enumerate(business_use_cases, 1):
            print(f"{i}.{use_case}")
        
        while True:
            try:
                use_case_choice = int(input("Enter the number of your business use case: "))
                if 1 <= use_case_choice <= len(business_use_cases):
                    self.user_profile["primary_use_cases"] = business_use_cases[use_case_choice - 1]
                    print(f"You selected: {business_use_cases[use_case_choice - 1]}")
                    break
                else:
                    print("Invalid selection. Please try again.")
            except ValueError:
                print("Please enter a valid number.")
        
    def generate_personalization_summary(self):
        """"Generate a summary of the personalized profile"""
        print("=== Personalisation Summary ===")
        for category, details in self.user_profile.items():
            print(f"\n{category.replace('_', ' ').title()}")
            if isinstance(details, dict):
                for key, value in details.items():
                    print(f"- {key.replace('_', ' ').title()}: {value}")
            else:
                print(f"-{details}")

    def run_personalization_process(self):
        """Orchestrate the entire personalization quesstionnaire"""
        print("Welcome to the AI Assistant Personalization Questionnaire!")
        print("This process will help us tailor the AI to your specific needs.\n")

        self.collect_personal_information()
        self.explore_professional_background()
        self.learning_preferences()
        self.communication_style()
        self.identify_specific_needs()

        print("\nPersonalization Complete!")
        self.generate_personalization_summary()

        self.save_profile()
        return self.user_profile
    
    def save_profile(self):
        """Write the current user_profile dict out to disk as JSON."""
        try:
            with open(self.profile_path, "w") as f:
                json.dump(self.user_profile, f, indent=2)
            print(f"Profile saved to {self.profile_path}")
        except IOError:
            print("Warning: could not save profile.")

        return self.user_profile


def interactive_assistant(user_profile):
    """
    An interactive thought bubble AI assistant which prompts users to engage with a single
    source application that allows you to access streams of communication, work , education tools,
    entertainment and personal use.
    """
    user_name = user_profile.get("personal_info", {}).get("name", "User")
    print(f"\nWelcome back, {user_name}! Your personalized AI assistant is now active.")
    print("Type your query below(or type 'exit' to quit):")

    while True:
        # A blank prompt for a new query.
        query = input("\n> ").strip().lower()

        # Sticky note and TextEdit note commands
        if query.startswith("sticky note"):
            content = multi_line_input("Enter sticky note content (finish with an empty line):")
            create_sticky(content)
            print("✅ Sticky note created.")
            continue

        if query.startswith("textedit note") or query.startswith("open textedit note"):
            content = multi_line_input("Enter TextEdit note content (finish with an empty line):")
            open_textedit_note(content)
            print("✅ TextEdit note opened.")
            continue

        # Handle "open <site> in chrome" commands
        # Note-taking commands
        if query.startswith("write note"):
            content = multi_line_input("Enter your note (finish with an empty line):")
            add_note(content)
            print("✅ Note saved.")
            continue

        if query.startswith("list notes"):
            notes = get_notes()
            if notes:
                print("=== Your Notes ===")
                for entry in notes:
                    print(f"- [{entry['timestamp']}] {entry['content']}")
            else:
                print("No notes yet.")
            continue
        # Search notes by keyword
        if query.startswith("search notes") or query.startswith("find note"):
            # Extract keyword if given inline, else prompt
            parts = query.split(maxsplit=2)
            if len(parts) > 2:
                keyword = parts[2]
            else:
                keyword = input("Enter keyword to search notes: ").strip()
            notes = get_notes()
            matches = [entry for entry in notes if keyword.lower() in entry["content"].lower()]
            if matches:
                print(f"=== Notes containing '{keyword}' ===")
                for entry in matches:
                    print(f"- [{entry['timestamp']}] {entry['content']}")
            else:
                print(f"No notes found containing '{keyword}'.")
            continue
        if query.startswith("open ") and (" in chrome" in query or " in google chrome" in query):
            site_query = query[len("open "):]
            # Strip known suffixes
            if site_query.endswith(" in google chrome"):
                site_name = site_query[: -len(" in google chrome")].strip()
            elif site_query.endswith(" in chrome"):
                site_name = site_query[: -len(" in chrome")].strip()
            else:
                site_name = site_query.strip()
            # Build a URL if not already one
            if site_name.startswith("http://") or site_name.startswith("https://"):
                url = site_name
            else:
                # Remove spaces and default to .com
                url = f"https://www.{site_name.replace(' ', '')}.com"
            open_chrome_url(url)
            continue

        if query == "exit":
            print("Goodbye! Have a great day!")
            break
    
        # Handle create new document or new doc commands directly for Pages
        if query in ("create new document", "new doc", "create doc", "new document"):
            content = multi_line_input("Enter content for new Pages document (finish with an empty line):")
            filename = f"PagesDoc_{datetime.now().strftime('%d%m%Y_%H%M%S')}.pages"
            create_pages_document(content, filename)
            print(f"✅ Pages document created and saved to: {filename}")
            continue

        # Handle new Pages document creation
        if query.startswith("open pages"):
            content = multi_line_input("Enter content for new Pages document (finish with an empty line):")
            filename = f"PagesDoc_{datetime.now().strftime('%d%m%Y_%H%M%S')}.pages"
            create_pages_document(content, filename)
            print(f"✅ Pages document created and saved to: {filename}")
            continue

        # Launch macOS applications via user request
        if query.startswith("open "):
            app_name = query[len("open "):].strip().title()
            open_application(app_name)
            continue

        if query.startswith("close ") or query.startswith("quit "):
            #figure out which prefix was used
            if query.startswith("close "):
                prefix_len = len("close ")
            else:
                prefix_len = len("quit ")
            app_name = query[prefix_len:].strip().title()
            close_application(app_name)
            continue 

        if query.startswith("minimize "):
            name = query[len("minimize "):].strip().title()
            if minimize_application(name):
                print(f"✅ Minimized {name}.")
            else:
                print(f"❌ Couldn't minimize {name}. Is it running?")
            continue
        
        if query.startswith("draft document") or query =="draft":
            draft_document_and_email()
            continue
        # In the interactive_assistant function

        if query.startswith("draft document and email") or query.startswith("create document and email") or query == "draft email document":
            draft_document_and_email()
            continue

        # New commands for document and email functionality 
        if query.startswith("create document") or query.startswith("write document"):
            content = multi_line_input("Enter the content for your document(finish with an empty line): ")
            file_path = create_document(content, f"Document_{datetime.now().strftime('%d%m%Y_%H%M%S')}.txt")
            print(f"✅ Document created and saved to: {file_path}")
            continue 

        if query.startswith("send email"):
            # Send email via Gmail in Chrome instead of the default mail app
            recipient = input("Enter recipient email address: ").strip()
            subject = input("Enter email subject: ").strip()
            body = multi_line_input("Enter email body (finish with an empty line):")
            ChromeService.compose_gmail(recipient, subject, body)
            continue
        
        if query.startswith("draft document and email") or query.startswith("create document and email"):
            draft_document_and_email()
            continue 

        if query.startswith("draft document") or query == "draft":
            create_and_send_document(start_with_email=False)  
            continue

        if query.startswith("draft email") or query == "email":
            compose_email()
            continue

        if query.startswith("draft document and email") or query.startswith("create document and email"):
            # For backward compatibility, you can either call:
            create_and_send_document(start_with_email=False)  # type: ignore # Or use your original function:
            # draft_document_and_email()
            continue
           
        # Email-specific commands
        if query.startswith("write email") or query == "write email in terminal":
            compose_email()
            continue

        # Open a sepcified URL in Chrome
        if query.startswith("open site "):
            url = query[len("open site "):].strip()
            open_chrome_url(url)
            continue

        # List and open most visited Chrome sites
        if "most visited sites" in query or "frequent sites" in query:
            sites = get_most_visited_sites(10)
            print("=== Most Visited Sites ===")
            for i, (url, title, count) in enumerate(sites, 1):
                print(f"{i}. {title} ({count} visits) - {url}")
            choice = input("Enter the number of the site to open (or press Enter to cancel): ").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(sites):
                selected_url = sites[int(choice) - 1][0]
                open_chrome_url(selected_url)
            continue

        # Compose an email in Gmail via Chrome
        if query.startswith("compose email in chrome") or query.startswith("open gmail compose"):
            recipient = input("Enter recipient email address: ").strip()
            subject = input("Enter email subject: ").strip()
            body = multi_line_input("Enter email body (finish with an empty line):")
            # URL-encode parameters
            to_param = quote(recipient)
            sub_param = quote(subject)
            body_param = quote(body)
            gmail_url = f"https://mail.google.com/mail/?view=cm&fs=1&to={to_param}&su={sub_param}&body={body_param}"
            open_chrome_url(gmail_url)
            continue

        # New command for sending Gmail through Chrome
        if query.startswith("send gmail") or query.startswith("compose gmail"):
            recipient = input("Enter recipient email address: ").strip()
            subject = input("Enter email subject: ").strip()
            body = multi_line_input("Enter email body (finish with an empty line):")
            ChromeService.compose_gmail(recipient, subject, body)
            continue

        # === TIMER COMMANDS ===
        # Start a focus timer
        if query.startswith("start timer") or query.startswith("set timer"):
            try:
                # Extract minutes from command
                parts = query.split()
                minutes = 25  # default
                name = "Focus Session"

                # Look for number in command
                for part in parts:
                    if part.isdigit():
                        minutes = int(part)
                        break

                # Check if they want to name the session
                if "for" in query:
                    name_part = query.split("for", 1)[1].strip()
                    if name_part and not name_part.isdigit():
                        name = name_part

                # Ask for reminder message
                reminder = input(f"Optional reminder message when timer completes (or press Enter to skip): ").strip()
                reminder = reminder if reminder else None

                timer_id = start_focus_timer(minutes, name, reminder)
                print(f"⏰ Timer started! ID: {timer_id}")

            except Exception as e:
                print(f"❌ Error starting timer: {e}")
            continue

        # Start Pomodoro session
        if query.startswith("start pomodoro") or query.startswith("pomodoro"):
            try:
                work_min = 25
                break_min = 5
                cycles = 4

                # Parse custom durations if provided
                if "work" in query:
                    # Extract work duration
                    import re
                    work_match = re.search(r'work (\d+)', query)
                    if work_match:
                        work_min = int(work_match.group(1))

                if "break" in query:
                    break_match = re.search(r'break (\d+)', query)
                    if break_match:
                        break_min = int(break_match.group(1))

                if "cycles" in query:
                    cycles_match = re.search(r'cycles (\d+)', query)
                    if cycles_match:
                        cycles = int(cycles_match.group(1))

                session_id = start_pomodoro(work_min, break_min, cycles)
                print(f"🍅 Pomodoro session started! Session ID: {session_id}")

            except Exception as e:
                print(f"❌ Error starting Pomodoro: {e}")
            continue

        # Custom timer with reminder integration
        if query.startswith("remind me in") or query.startswith("set reminder timer"):
            try:
                # Extract time and message
                import re
                time_match = re.search(r'(\d+)\s*(minute|min|hour|hr)', query)

                if time_match:
                    duration = int(time_match.group(1))
                    unit = time_match.group(2)

                    if unit in ['hour', 'hr']:
                        duration *= 60  # convert to minutes

                    message = input("What should I remind you about? ").strip()
                    create_reminder = input("Also create macOS reminder? (y/n): ").strip().lower() == 'y'

                    timer_id = start_custom_timer(duration, message, create_reminder)
                    print(f"⏰ Reminder timer set for {duration} minutes")
                else:
                    print("Please specify time like 'remind me in 30 minutes' or 'remind me in 2 hours'")

            except Exception as e:
                print(f"❌ Error setting reminder timer: {e}")
            continue

        # List active timers
        if query.startswith("list timers") or query == "active timers":
            active = list_active_timers()
            if active:
                print("=== Active Timers ===")
                for timer_id in active:
                    status = get_timer_status(timer_id)
                    if status:
                        remaining = int(status['remaining_minutes'])
                        print(f"⏰ {status['name']}: {remaining} minutes remaining")
            else:
                print("No active timers.")
            continue

        # Cancel timer
        if query.startswith("cancel timer") or query.startswith("stop timer"):
            active = list_active_timers()
            if not active:
                print("No active timers to cancel.")
                continue

            if len(active) == 1:
                if cancel_timer(active[0]):
                    print("✅ Timer cancelled.")
            else:
                print("=== Active Timers ===")
                for i, timer_id in enumerate(active, 1):
                    status = get_timer_status(timer_id)
                    if status:
                        print(f"{i}. {status['name']}")

                try:
                    choice = int(input("Enter timer number to cancel: ")) - 1
                    if 0 <= choice < len(active):
                        if cancel_timer(active[choice]):
                            print("✅ Timer cancelled.")
                    else:
                        print("Invalid selection.")
                except ValueError:
                    print("Invalid input.")
            continue

        # Productivity stats
        if query.startswith("productivity stats") or query == "timer stats":
            try:
                days = 7  # default
                if "week" in query:
                    days = 7
                elif "month" in query:
                    days = 30
                elif "today" in query:
                    days = 1

                stats = get_productivity_stats(days)

                print(f"\n=== Productivity Stats (Last {days} days) ===")
                print(f"Total sessions: {stats['total_sessions']}")
                print(f"Total focus time: {stats['total_focus_time_hours']} hours")
                print(f"Focus sessions: {stats['focus_sessions']}")
                print(f"Pomodoro sessions: {stats['pomodoro_sessions']}")
                if stats['average_session_length'] > 0:
                    print(f"Average session: {stats['average_session_length']} minutes")

            except Exception as e:
                print(f"❌ Error getting stats: {e}")
            continue

        # Timer help
        if query == "timer help" or query == "help timers":
            print("\n=== Timer Commands ===")
            print("⏰ start timer [minutes] [for name] - Start focus timer")
            print("🍅 start pomodoro - Start Pomodoro session")
            print("📅 remind me in [time] - Set reminder timer")
            print("📋 list timers - Show active timers")
            print("❌ cancel timer - Cancel active timer")
            print("📊 productivity stats - Show focus time statistics")
            print("❓ timer help - Show this help")
            print("\nExamples:")
            print("- start timer 30 for writing")
            print("- remind me in 45 minutes")
            print("- start pomodoro")
            continue

    # Enhanced Timer and Reminder System
# Add these classes and functions to your existing codebase

import schedule
import time
from datetime import datetime, timedelta
from typing import Optional, Dict, List
import threading
import json
from pathlib import Path
from dataclasses import dataclass, asdict
import subprocess

@dataclass
class RecurringReminder:
    """Represents a recurring reminder"""
    id: str
    message: str
    interval_type: str  # "hourly", "daily", "weekly", "custom"
    interval_value: int  # For custom intervals (e.g., every 2 hours)
    start_time: Optional[str] = None  # For daily reminders (e.g., "07:00")
    end_time: Optional[str] = None    # When to stop recurring reminders
    created_at: str = None
    active: bool = True
    last_triggered: Optional[str] = None

class EnhancedReminderService:
    """Enhanced service for recurring reminders and scheduled tasks"""
    
    REMINDERS_PATH = Path.home() / ".ai_assistant_recurring_reminders.json"
    
    def __init__(self):
        self.recurring_reminders: List[RecurringReminder] = []
        self.scheduler_thread = None
        self.running = False
        self.load_reminders()
        self.start_scheduler()
    
    def load_reminders(self):
        """Load saved recurring reminders"""
        if self.REMINDERS_PATH.exists():
            try:
                with open(self.REMINDERS_PATH, 'r') as f:
                    data = json.load(f)
                    self.recurring_reminders = [RecurringReminder(**reminder) for reminder in data]
            except (json.JSONDecodeError, IOError):
                self.recurring_reminders = []
    
    def save_reminders(self):
        """Save recurring reminders to disk"""
        reminders_data = [asdict(reminder) for reminder in self.recurring_reminders]
        with open(self.REMINDERS_PATH, 'w') as f:
            json.dump(reminders_data, f, indent=2)
    
    def add_hourly_reminder(self, message: str, start_hour: int = None) -> str:
        """Add a reminder that triggers every hour"""
        reminder_id = f"hourly_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        reminder = RecurringReminder(
            id=reminder_id,
            message=message,
            interval_type="hourly",
            interval_value=1,
            start_time=f"{start_hour:02d}:00" if start_hour else None,
            created_at=datetime.now().isoformat(),
            active=True
        )
        
        self.recurring_reminders.append(reminder)
        self.save_reminders()
        
        # Schedule the reminder
        if start_hour:
            schedule.every().hour.at(":00").do(self._trigger_reminder, reminder_id)
        else:
            schedule.every().hour.do(self._trigger_reminder, reminder_id)
        
        print(f"⏰ Hourly reminder set: '{message}'")
        if start_hour:
            print(f"   Starting from {start_hour:02d}:00 each day")
        
        return reminder_id
    
    def add_daily_reminder(self, message: str, time_str: str) -> str:
        """Add a daily reminder at a specific time (e.g., '07:00')"""
        reminder_id = f"daily_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        reminder = RecurringReminder(
            id=reminder_id,
            message=message,
            interval_type="daily",
            interval_value=1,
            start_time=time_str,
            created_at=datetime.now().isoformat(),
            active=True
        )
        
        self.recurring_reminders.append(reminder)
        self.save_reminders()
        
        # Schedule the daily reminder
        schedule.every().day.at(time_str).do(self._trigger_reminder, reminder_id)
        
        print(f"📅 Daily reminder set for {time_str}: '{message}'")
        return reminder_id
    
    def add_custom_interval_reminder(self, message: str, interval_minutes: int) -> str:
        """Add a reminder with custom interval in minutes"""
        reminder_id = f"custom_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        reminder = RecurringReminder(
            id=reminder_id,
            message=message,
            interval_type="custom",
            interval_value=interval_minutes,
            created_at=datetime.now().isoformat(),
            active=True
        )
        
        self.recurring_reminders.append(reminder)
        self.save_reminders()
        
        # Schedule the custom interval reminder
        schedule.every(interval_minutes).minutes.do(self._trigger_reminder, reminder_id)
        
        print(f"⏰ Custom reminder set every {interval_minutes} minutes: '{message}'")
        return reminder_id
    
    def _trigger_reminder(self, reminder_id: str):
        """Trigger a specific reminder"""
        reminder = next((r for r in self.recurring_reminders if r.id == reminder_id), None)
        if not reminder or not reminder.active:
            return
        
        # Update last triggered time
        reminder.last_triggered = datetime.now().isoformat()
        self.save_reminders()
        
        # Show notification
        self._show_notification(f"Reminder: {reminder.message}", 
                               f"Recurring {reminder.interval_type} reminder")
        
        # Also create a macOS reminder for important reminders
        if reminder.interval_type in ["daily", "hourly"]:
            self._create_macos_reminder(
                f"Recurring Reminder: {reminder.message}",
                f"This is your {reminder.interval_type} reminder",
                datetime.now()
            )
    
    def _show_notification(self, title: str, message: str):
        """Show macOS notification"""
        script = f'''
        display notification "{message}" with title "{title}" sound name "Ping"
        '''
        try:
            subprocess.run(["osascript", "-e", script], check=True)
        except subprocess.CalledProcessError:
            print(f"🔔 {title}: {message}")
    
    def _create_macos_reminder(self, title: str, body: str, reminder_time: datetime):
        """Create a macOS Reminder"""
        script = f'''
        tell application "Reminders"
          tell list "Reminders"
            make new reminder with properties {{
              name:"{title}",
              body:"{body}"
            }}
          end tell
        end tell
        '''
        try:
            subprocess.run(["osascript", "-e", script], check=True)
        except subprocess.CalledProcessError:
            pass  # Fail silently for reminders
    
    def start_scheduler(self):
        """Start the background scheduler thread"""
        if not self.running:
            self.running = True
            self.scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
            self.scheduler_thread.start()
    
    def _run_scheduler(self):
        """Run the scheduler in background"""
        while self.running:
            schedule.run_pending()
            time.sleep(1)
    
    def stop_scheduler(self):
        """Stop the background scheduler"""
        self.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join()
    
    def list_active_reminders(self) -> List[RecurringReminder]:
        """List all active recurring reminders"""
        return [r for r in self.recurring_reminders if r.active]
    
    def deactivate_reminder(self, reminder_id: str) -> bool:
        """Deactivate a recurring reminder"""
        reminder = next((r for r in self.recurring_reminders if r.id == reminder_id), None)
        if reminder:
            reminder.active = False
            self.save_reminders()
            # Clear from schedule
            schedule.clear(reminder_id)
            return True
        return False
    
    def parse_reminder_command(self, command: str) -> Dict:
        """Parse natural language reminder commands"""
        command = command.lower().strip()
        
        # Parse "remind me to [action] every [interval]"
        if "every hour" in command or "each hour" in command:
            message = self._extract_reminder_message(command, ["every hour", "each hour"])
            return {"type": "hourly", "message": message}
        
        elif "daily at" in command:
            message = self._extract_reminder_message(command, ["daily at"])
            time_match = None
            import re
            # Look for time patterns like "7am", "07:00", "7:00"
            time_patterns = [
                r'(\d{1,2}):(\d{2})',  # 07:00, 7:30
                r'(\d{1,2})am',        # 7am
                r'(\d{1,2})pm',        # 7pm
            ]
            
            for pattern in time_patterns:
                match = re.search(pattern, command)
                if match:
                    if 'am' in pattern or 'pm' in pattern:
                        hour = int(match.group(1))
                        if 'pm' in pattern and hour != 12:
                            hour += 12
                        elif 'am' in pattern and hour == 12:
                            hour = 0
                        time_str = f"{hour:02d}:00"
                    else:
                        hour = int(match.group(1))
                        minute = int(match.group(2))
                        time_str = f"{hour:02d}:{minute:02d}"
                    
                    return {"type": "daily", "message": message, "time": time_str}
            
            # Default to 7am if no time specified
            return {"type": "daily", "message": message, "time": "07:00"}
        
        elif "every" in command and ("minute" in command or "hour" in command):
            import re
            # Extract interval like "every 30 minutes" or "every 2 hours"
            interval_match = re.search(r'every (\d+) (minute|hour)s?', command)
            if interval_match:
                value = int(interval_match.group(1))
                unit = interval_match.group(2)
                
                if unit == "hour":
                    value *= 60  # Convert to minutes
                
                message = self._extract_reminder_message(command, [f"every {interval_match.group(0)}"])
                return {"type": "custom", "message": message, "interval": value}
        
        # Default case - treat as one-time reminder
        return {"type": "unknown", "message": command}
    
    def _extract_reminder_message(self, command: str, remove_phrases: List[str]) -> str:
        """Extract the main message from a reminder command"""
        # Remove common prefixes
        prefixes = ["remind me to", "remind me", "set reminder to", "set reminder"]
        message = command
        
        for prefix in prefixes:
            if message.startswith(prefix):
                message = message[len(prefix):].strip()
                break
        
        # Remove interval phrases
        for phrase in remove_phrases:
            message = message.replace(phrase, "").strip()
        
        # Clean up extra words
        message = message.replace(" please", "").strip()
        
        return message or "Reminder"

# Integration functions for your existing codebase
def setup_enhanced_reminders():
    """Initialize the enhanced reminder service"""
    global enhanced_reminder_service
    enhanced_reminder_service = EnhancedReminderService()
    return enhanced_reminder_service

def parse_and_set_reminder(command: str) -> str:
    """Parse a natural language reminder command and set appropriate reminder"""
    parsed = enhanced_reminder_service.parse_reminder_command(command)
    
    if parsed["type"] == "hourly":
        return enhanced_reminder_service.add_hourly_reminder(parsed["message"])
    
    elif parsed["type"] == "daily":
        return enhanced_reminder_service.add_daily_reminder(
            parsed["message"], 
            parsed.get("time", "07:00")
        )
    
    elif parsed["type"] == "custom":
        return enhanced_reminder_service.add_custom_interval_reminder(
            parsed["message"], 
            parsed["interval"]
        )
    
    else:
        print(f"❌ Could not parse reminder command: {command}")
        print("Try commands like:")
        print("- 'remind me to drink water every hour'")
        print("- 'remind me to take vitamins daily at 7am'")
        print("- 'remind me to stretch every 30 minutes'")
        return None

 # The following code is foundational and can be changed to NLP or other.
    if "document" in query or "file" in query:
        print("It looks like youwant to work with a document or file.")
        print("Available commands:")
        print(" - create document: Create a new document with text you enter in the terminal")
        print(" - draft document: Open TextEdit for interactive drafting")
        print(" -draft document and email: create a document and email it")
    elif "photo" in query or "image" in query:
        print("I am able to support this imagery request.[Feature to be implemented]")
    elif "email" in query:
        print(" - send email: Create and send an email")
        print(" - draft document and email: Create a document and email it")
    elif "open" in query and "application" in query:
        print("Wait a moment while I gather those items. [Feature to be implemented]")
    else:
        print("I am yet to understand that command. Please try another query or type 'exit' to quit.")

if __name__ == "__main__":
    main()
    