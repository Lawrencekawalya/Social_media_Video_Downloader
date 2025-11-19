import tkinter as tk
from tkinter import messagebox, ttk, filedialog
import yt_dlp
import os
import threading
import re
from urllib.parse import urlparse
import subprocess
import platform
import glob

# UI root
root = tk.Tk()
root.title("Social Media Downloader")
root.geometry("520x500")

# Global variables
current_download_thread = None
is_paused = False
download_cancelled = False
last_download_path = None
last_downloaded_file = None

class DownloadQueue:
    def __init__(self):
        self.queue = []
        self.downloading = False
    
    def add_to_queue(self, url, choice, folder, quality):
        self.queue.append({'url': url, 'choice': choice, 'folder': folder, 'quality': quality})
        self.update_queue_display()
    
    def process_next(self):
        if self.queue and not self.downloading:
            item = self.queue.pop(0)
            self.downloading = True
            self.update_queue_display()
            return item
        return None
    
    def clear_queue(self):
        self.queue.clear()
        self.update_queue_display()
    
    def update_queue_display(self):
        """Update queue status in UI"""
        queue_text = f"Downloads in queue: {len(self.queue)}"
        root.after(0, lambda: queue_label.config(text=queue_text))

# Initialize queue
download_queue = DownloadQueue()

# Helper functions
def get_default_download_folder():
    return os.path.join(os.path.expanduser("~"), "Downloads")

def is_valid_url(url):
    """Enhanced URL validation for social media platforms"""
    try:
        result = urlparse(url)
        supported_domains = [
            'youtube.com', 'youtu.be', 'instagram.com', 'tiktok.com',
            'twitter.com', 'x.com', 'facebook.com', 'fb.watch',
            'vimeo.com', 'dailymotion.com', 'reddit.com', 'twitch.tv'
        ]
        domain_valid = any(domain in result.netloc for domain in supported_domains)
        return all([result.scheme in ['http', 'https'], result.netloc, domain_valid])
    except Exception:
        return False

def validate_folder(path):
    """Check if folder exists and is writable"""
    if not path or not path.strip():
        return False
    if not os.path.exists(path):
        try:
            os.makedirs(path, exist_ok=True)
            return True
        except:
            return False
    return os.access(path, os.W_OK)

def sanitize_filename(filename):
    """Remove or replace characters that are problematic in filenames"""
    # Remove characters that are problematic in filenames
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, '')
    # Replace multiple spaces with single space
    filename = re.sub(r'\s+', ' ', filename)
    return filename.strip()

def check_existing_download(url, out_folder, choice):
    """Check if this URL has already been downloaded - FIXED VERSION"""
    try:
        with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
            info = ydl.extract_info(url, download=False)
            video_id = info.get('id', 'unknown')
            title = info.get('title', 'Unknown')
            uploader = info.get('uploader', 'Unknown')
            
            # Sanitize the title and uploader for filename matching
            safe_title = sanitize_filename(title)
            safe_uploader = sanitize_filename(uploader)
            
            # Create search patterns - be more flexible with the pattern
            base_pattern = f"{safe_uploader} - {safe_title} [{video_id}]"
            
            # Check if file exists with different extensions
            possible_extensions = ['.mp4', '.mkv', '.webm', '.mp3', '.m4a', '.avi', '.mov']
            
            for ext in possible_extensions:
                expected_filename = base_pattern + ext
                expected_path = os.path.join(out_folder, expected_filename)
                if os.path.exists(expected_path):
                    return expected_path, title, uploader
            
            # Also check for files that might have slightly different naming
            # due to special character handling
            for file in os.listdir(out_folder):
                if video_id in file and (safe_uploader in file or uploader in file):
                    file_path = os.path.join(out_folder, file)
                    if os.path.isfile(file_path):
                        return file_path, title, uploader
            
            return None, title, uploader
            
    except Exception as e:
        print(f"Error checking existing download: {e}")
        return None, "Unknown", "Unknown"

def find_latest_downloaded_file(download_folder, url):
    """Find the most recently downloaded file in the folder"""
    try:
        # Get all files in the download folder
        all_files = []
        for file in os.listdir(download_folder):
            file_path = os.path.join(download_folder, file)
            if os.path.isfile(file_path):
                all_files.append(file_path)
        
        if not all_files:
            return None
        
        # Sort by modification time (newest first)
        all_files.sort(key=os.path.getmtime, reverse=True)
        
        # Return the most recent file
        return all_files[0]
        
    except Exception as e:
        print(f"Error finding latest file: {e}")
        return None

def open_download_folder_with_selection(folder_path, file_path=None):
    """Open the download folder with file selected"""
    try:
        system = platform.system()
        
        if file_path and os.path.exists(file_path):
            if system == "Windows":
                subprocess.Popen(['explorer', '/select,', os.path.normpath(file_path)])
                return True
            elif system == "Darwin":
                subprocess.Popen(['open', '-R', file_path])
                return True
            elif system == "Linux":
                try:
                    subprocess.Popen(['nautilus', '--select', file_path])
                    return True
                except:
                    try:
                        subprocess.Popen(['dolphin', '--select', file_path])
                        return True
                    except:
                        subprocess.Popen(['xdg-open', folder_path])
                        return True
            else:
                subprocess.Popen(['xdg-open', folder_path])
                return True
        else:
            if system == "Windows":
                os.startfile(folder_path)
            elif system == "Darwin":
                subprocess.Popen(["open", folder_path])
            else:
                subprocess.Popen(["xdg-open", folder_path])
            return True
            
    except Exception as e:
        print(f"Error opening folder with selection: {e}")
        return False

def show_download_complete_dialog(download_folder, downloaded_file=None, is_duplicate=False, existing_file=None):
    """Show completion dialog - enhanced with duplicate info"""
    global last_download_path, last_downloaded_file
    
    last_download_path = download_folder
    last_downloaded_file = downloaded_file
    
    # Create custom dialog
    dialog = tk.Toplevel(root)
    dialog.title("Download Complete" if not is_duplicate else "File Already Exists")
    dialog.geometry("450x250" if is_duplicate else "450x220")
    dialog.transient(root)
    dialog.grab_set()
    dialog.resizable(False, False)
    
    # Center the dialog
    dialog.update_idletasks()
    x = root.winfo_x() + (root.winfo_width() - dialog.winfo_width()) // 2
    y = root.winfo_y() + (root.winfo_height() - dialog.winfo_height()) // 2
    dialog.geometry(f"+{x}+{y}")
    
    if is_duplicate:
        # Duplicate file dialog
        tk.Label(dialog, text="⚠️ File Already Exists", font=('Arial', 12, 'bold'), fg='orange').pack(pady=10)
        tk.Label(dialog, text="This video has already been downloaded previously.", font=('Arial', 9)).pack(pady=5)
        
        if existing_file:
            filename = os.path.basename(existing_file)
            tk.Label(dialog, text=f"Existing file: {filename}", font=('Arial', 9, 'bold'), fg='blue').pack(pady=2)
            # Show file size if available
            try:
                file_size = os.path.getsize(existing_file)
                size_mb = file_size / (1024 * 1024)
                tk.Label(dialog, text=f"File size: {size_mb:.1f} MB", font=('Arial', 8), fg='gray').pack(pady=2)
            except:
                pass
        
        tk.Label(dialog, text="Located in:", font=('Arial', 9)).pack(pady=5)
        path_label = tk.Label(dialog, text=download_folder, font=('Arial', 8), fg='blue', wraplength=400, justify='left')
        path_label.pack(pady=5)
    else:
        # Normal completion dialog
        tk.Label(dialog, text="✅ Download Complete!", font=('Arial', 12, 'bold'), fg='green').pack(pady=10)
        tk.Label(dialog, text="File has been successfully downloaded to:", font=('Arial', 9)).pack(pady=5)
        path_label = tk.Label(dialog, text=download_folder, font=('Arial', 8), fg='blue', wraplength=400, justify='left')
        path_label.pack(pady=5)
        
        if downloaded_file and os.path.exists(downloaded_file):
            filename = os.path.basename(downloaded_file)
            file_label = tk.Label(dialog, text=f"File: {filename}", font=('Arial', 9, 'bold'), fg='darkgreen')
            file_label.pack(pady=2)
    
    # Buttons frame
    button_frame = tk.Frame(dialog)
    button_frame.pack(pady=15)
    
    def open_folder_and_close():
        file_to_open = existing_file if is_duplicate else downloaded_file
        open_download_folder_with_selection(download_folder, file_to_open)
        dialog.destroy()
    
    def close_dialog():
        dialog.destroy()
    
    # Open Folder button
    open_btn = tk.Button(button_frame, text="Open Folder", command=open_folder_and_close, 
                        bg="#4CAF50", fg="white", font=('Arial', 9, 'bold'), width=12)
    open_btn.pack(side='left', padx=5)
    
    # OK button
    ok_btn = tk.Button(button_frame, text="OK", command=close_dialog, 
                      bg="#2196F3", fg="white", font=('Arial', 9), width=8)
    ok_btn.pack(side='left', padx=5)
    
    # Bind Enter key to open folder, Escape to close
    dialog.bind('<Return>', lambda e: open_folder_and_close())
    dialog.bind('<Escape>', lambda e: close_dialog())
    
    # Set focus to Open Folder button
    open_btn.focus_set()

# Progress hook
def progress_hook(d):
    status = d.get('status')
    if status == 'downloading':
        percent_str = d.get('_percent_str') or d.get('percent') or "0.0%"
        try:
            percent = float(str(percent_str).strip().replace('%',''))
        except Exception:
            percent = 0.0
        
        speed = d.get('_speed_str', 'N/A')
        eta = d.get('_eta_str', 'N/A')
        
        progress_text = f"{percent:.1f}% | Speed: {speed} | ETA: {eta}"
        root.after(0, lambda: progress_var.set(percent))
        root.after(0, lambda: progress_label.config(text=progress_text))
        
    elif status == 'finished':
        root.after(0, lambda: progress_var.set(100))
        root.after(0, lambda: progress_label.config(text="100% | Completed!"))

# def download_thread(url, choice, out_folder, quality):
#     global is_paused, download_cancelled, last_downloaded_file
    
#     # DEBUG: Print that we're checking for duplicates
#     print(f"Checking for existing download: {url}")
    
#     # First, check if file already exists
#     existing_file, title, uploader = check_existing_download(url, out_folder, choice)
    
#     if existing_file:
#         # DEBUG: Print duplicate found
#         print(f"DUPLICATE FOUND: {existing_file}")
        
#         # File already exists - show duplicate message and skip download
#         root.after(0, lambda: show_download_complete_dialog(out_folder, existing_file, is_duplicate=True, existing_file=existing_file))
        
#         # Clean up and return without downloading
#         root.after(0, lambda: download_button.config(state='normal'))
#         root.after(0, lambda: pause_button.config(state='disabled'))
#         root.after(0, lambda: cancel_button.config(state='disabled'))
#         download_queue.downloading = False
        
#         # Process next in queue
#         next_item = download_queue.process_next()
#         if next_item:
#             root.after(1000, lambda: start_download_item(next_item))
#         return
#     else:
#         # DEBUG: Print no duplicate found
#         print("No duplicate found - proceeding with download")

#     # Enhanced options for better platform support
#     common_opts = {
#         'outtmpl': os.path.join(out_folder, '%(uploader)s - %(title)s [%(id)s].%(ext)s'),
#         'progress_hooks': [progress_hook],
#         'noprogress': True,
#         'quiet': True,
#         'no_warnings': False,
#         'ignoreerrors': False,
#         'extract_flat': False,
#         'wait_for_video': (5, 10),
#     }

#     if 'instagram.com' in url:
#         common_opts.update({
#             'extractor_retries': 3,
#             'fragment_retries': 3,
#             'retries': 3,
#             'file_access_retries': 3,
#         })
    
#     # Format selection
#     if choice == 'video':
#         if quality == 'best':
#             format_selector = 'bestvideo+bestaudio/best'
#         elif quality == 'hd':
#             format_selector = 'best[height<=1080]/best'
#         elif quality == 'sd':
#             format_selector = 'best[height<=720]/best'
#         elif quality == 'audio_only':
#             format_selector = 'bestaudio/best'
#         else:
#             format_selector = 'bestvideo+bestaudio/best'
        
#         opts = {**common_opts, 'format': format_selector}
#     else:
#         opts = {
#             **common_opts, 
#             'format': 'bestaudio/best',
#             'postprocessors': [{
#                 'key': 'FFmpegExtractAudio', 
#                 'preferredcodec': 'mp3',
#                 'preferredquality': '192'
#             }]
#         }

#     # Download with enhanced error handling
#     try:
#         with yt_dlp.YoutubeDL(opts) as ydl:
#             if download_cancelled:
#                 root.after(0, lambda: messagebox.showinfo("Cancelled", "Download was cancelled."))
#                 return
                
#             ydl.download([url])
            
#         if not download_cancelled:
#             # Find the downloaded file
#             downloaded_file = find_latest_downloaded_file(out_folder, url)
#             last_downloaded_file = downloaded_file
            
#             # Use our custom completion dialog with file selection
#             root.after(0, lambda: show_download_complete_dialog(out_folder, downloaded_file))
        
#     except yt_dlp.DownloadError as e:
#         if not download_cancelled:
#             error_msg = str(e)
#             root.after(0, lambda: messagebox.showerror("Download Error", f"Download failed:\n{error_msg}"))
#     except Exception as e:
#         if not download_cancelled:
#             root.after(0, lambda: messagebox.showerror("Error", f"Unexpected error:\n{str(e)[:200]}"))
#     finally:
#         root.after(0, lambda: download_button.config(state='normal'))
#         root.after(0, lambda: pause_button.config(state='disabled'))
#         root.after(0, lambda: cancel_button.config(state='disabled'))
#         download_queue.downloading = False
#         is_paused = False
#         download_cancelled = False
        
#         # Process next in queue
#         next_item = download_queue.process_next()
#         if next_item:
#             root.after(1000, lambda: start_download_item(next_item))
def download_thread(url, choice, out_folder, quality):
    global is_paused, download_cancelled, last_downloaded_file
    
    # DEBUG: Print that we're checking for duplicates
    print(f"Checking for existing download: {url}")
    
    # First, check if file already exists
    existing_file, title, uploader = check_existing_download(url, out_folder, choice)
    
    # UPDATE METADATA DISPLAY HERE - whether duplicate or not
    try:
        with yt_dlp.YoutubeDL({'quiet': True, 'ignoreerrors': True}) as ydl:
            info = ydl.extract_info(url, download=False)
            if info:
                title = info.get('title', 'Unknown')
                uploader = info.get('uploader') or info.get('uploader_id') or 'Unknown'
                duration = info.get('duration', 'Unknown')
                views = info.get('view_count', 'Unknown')
                extractor = info.get('extractor', 'Unknown platform')
                
                meta_text = f"Platform: {extractor}\nTitle: {title}\nUploader: {uploader}"
                if duration != 'Unknown':
                    minutes = duration // 60
                    seconds = duration % 60
                    meta_text += f"\nDuration: {minutes}:{seconds:02d}"
                if views != 'Unknown':
                    meta_text += f"\nViews: {views:,}"
                    
                root.after(0, lambda: meta_label.config(text=meta_text))
            else:
                root.after(0, lambda: meta_label.config(text="Could not extract video information"))
    except Exception as e:
        error_msg = str(e)
        root.after(0, lambda: meta_label.config(text=f"Metadata error: {error_msg}"))
    
    if existing_file:
        # DEBUG: Print duplicate found
        print(f"DUPLICATE FOUND: {existing_file}")
        
        # File already exists - show duplicate message and skip download
        root.after(0, lambda: show_download_complete_dialog(out_folder, existing_file, is_duplicate=True, existing_file=existing_file))
        
        # Clean up and return without downloading
        root.after(0, lambda: download_button.config(state='normal'))
        root.after(0, lambda: pause_button.config(state='disabled'))
        root.after(0, lambda: cancel_button.config(state='disabled'))
        download_queue.downloading = False
        
        # Process next in queue
        next_item = download_queue.process_next()
        if next_item:
            root.after(1000, lambda: start_download_item(next_item))
        return
    else:
        # DEBUG: Print no duplicate found
        print("No duplicate found - proceeding with download")

    # Enhanced options for better platform support
    common_opts = {
        'outtmpl': os.path.join(out_folder, '%(uploader)s - %(title)s [%(id)s].%(ext)s'),
        'progress_hooks': [progress_hook],
        'noprogress': True,
        'quiet': True,
        'no_warnings': False,
        'ignoreerrors': False,
        'extract_flat': False,
        'wait_for_video': (5, 10),
    }

    if 'instagram.com' in url:
        common_opts.update({
            'extractor_retries': 3,
            'fragment_retries': 3,
            'retries': 3,
            'file_access_retries': 3,
        })
    
    # Format selection
    if choice == 'video':
        if quality == 'best':
            format_selector = 'bestvideo+bestaudio/best'
        elif quality == 'hd':
            format_selector = 'best[height<=1080]/best'
        elif quality == 'sd':
            format_selector = 'best[height<=720]/best'
        elif quality == 'audio_only':
            format_selector = 'bestaudio/best'
        else:
            format_selector = 'bestvideo+bestaudio/best'
        
        opts = {**common_opts, 'format': format_selector}
    else:
        opts = {
            **common_opts, 
            'format': 'bestaudio/best',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio', 
                'preferredcodec': 'mp3',
                'preferredquality': '192'
            }]
        }

    # Download with enhanced error handling
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            if download_cancelled:
                root.after(0, lambda: messagebox.showinfo("Cancelled", "Download was cancelled."))
                return
                
            ydl.download([url])
            
        if not download_cancelled:
            # Find the downloaded file
            downloaded_file = find_latest_downloaded_file(out_folder, url)
            last_downloaded_file = downloaded_file
            
            # Use our custom completion dialog with file selection
            root.after(0, lambda: show_download_complete_dialog(out_folder, downloaded_file))
        
    except yt_dlp.DownloadError as e:
        if not download_cancelled:
            error_msg = str(e)
            root.after(0, lambda: messagebox.showerror("Download Error", f"Download failed:\n{error_msg}"))
    except Exception as e:
        if not download_cancelled:
            root.after(0, lambda: messagebox.showerror("Error", f"Unexpected error:\n{str(e)[:200]}"))
    finally:
        root.after(0, lambda: download_button.config(state='normal'))
        root.after(0, lambda: pause_button.config(state='disabled'))
        root.after(0, lambda: cancel_button.config(state='disabled'))
        download_queue.downloading = False
        is_paused = False
        download_cancelled = False
        
        # Process next in queue
        next_item = download_queue.process_next()
        if next_item:
            root.after(1000, lambda: start_download_item(next_item))

def start_download_item(item):
    """Start download from queue item"""
    url = item['url']
    choice = item['choice']
    folder = item['folder']
    quality = item['quality']
    
    download_button.config(state='disabled')
    progress_var.set(0)
    progress_label.config(text="0% | Starting...")
    meta_label.config(text="Fetching metadata...")
    
    global current_download_thread
    current_download_thread = threading.Thread(
        target=download_thread, 
        args=(url, choice, folder, quality), 
        daemon=True
    )
    current_download_thread.start()

def start_download():
    url = url_entry.get().strip()
    
    if not url:
        messagebox.showerror("Error", "Please enter a URL.")
        return
    
    if not is_valid_url(url):
        messagebox.showerror("Error", 
            "Please enter a valid URL from supported platforms.")
        return
    
    choice = choice_var.get()
    out_folder = folder_var.get() or get_default_download_folder()
    quality = quality_var.get()
    
    if not validate_folder(out_folder):
        messagebox.showerror("Error", "Invalid or non-writable download folder.")
        return
    
    if 'instagram.com' in url:
        result = messagebox.askyesno(
            "Instagram Download", 
            "Instagram downloads may require authentication.\nContinue anyway?"
        )
        if not result:
            return
    
    if download_queue.downloading:
        download_queue.add_to_queue(url, choice, out_folder, quality)
        messagebox.showinfo("Added to Queue", "Download added to queue.")
        return
    
    download_queue.add_to_queue(url, choice, out_folder, quality)
    next_item = download_queue.process_next()
    if next_item:
        start_download_item(next_item)

# [Rest of the UI code remains the same...]

def choose_folder():
    folder = filedialog.askdirectory()
    if folder:
        folder_var.set(folder)

def open_last_download_folder():
    """Open the last download folder with file selected"""
    global last_download_path, last_downloaded_file
    if last_download_path and os.path.exists(last_download_path):
        open_download_folder_with_selection(last_download_path, last_downloaded_file)
    else:
        current_folder = folder_var.get() or get_default_download_folder()
        if os.path.exists(current_folder):
            open_download_folder_with_selection(current_folder)

def pause_download():
    global is_paused
    is_paused = True
    pause_button.config(state='disabled')
    resume_button.config(state='normal')
    progress_label.config(text=progress_label.cget("text") + " | PAUSED")

def resume_download():
    global is_paused
    is_paused = False
    pause_button.config(state='normal')
    resume_button.config(state='disabled')
    progress_label.config(text=progress_label.cget("text").replace(" | PAUSED", ""))

def cancel_download():
    global download_cancelled
    download_cancelled = True
    pause_button.config(state='disabled')
    resume_button.config(state='disabled')
    cancel_button.config(state='disabled')
    progress_label.config(text="Cancelling...")

def clear_queue():
    if download_queue.queue:
        download_queue.clear_queue()
        messagebox.showinfo("Queue Cleared", "All queued downloads have been cleared.")

def show_supported_platforms():
    platforms = [
        "✅ YouTube (youtube.com, youtu.be)",
        "✅ Instagram (instagram.com) - Limited*",
        "✅ TikTok (tiktok.com)",
        "✅ Twitter/X (twitter.com, x.com)",
        "✅ Facebook (facebook.com, fb.watch)",
        "✅ Vimeo (vimeo.com)",
        "",
        "* Instagram may require cookies/authentication"
    ]
    messagebox.showinfo("Supported Platforms", "\n".join(platforms))

# UI components
tk.Label(root, text="Video/Audio URL:").pack(padx=10, pady=(12,4), anchor='w')

url_frame = tk.Frame(root)
url_entry = tk.Entry(url_frame, width=60)
url_entry.pack(side='left', padx=(0,5))
tk.Button(url_frame, text="Platforms", command=show_supported_platforms, width=8).pack(side='left')
url_frame.pack(padx=10, pady=(0,8))

# Media type selection
choice_var = tk.StringVar(value="video")
frame = tk.Frame(root)
tk.Radiobutton(frame, text="Video", variable=choice_var, value="video").pack(side='left', padx=6)
tk.Radiobutton(frame, text="Audio (MP3)", variable=choice_var, value="audio").pack(side='left', padx=6)
frame.pack(padx=10, anchor='w')

# Quality selection
quality_var = tk.StringVar(value="best")
quality_frame = tk.Frame(root)
tk.Label(quality_frame, text="Quality:").pack(side='left')
tk.Radiobutton(quality_frame, text="Best", variable=quality_var, value="best").pack(side='left', padx=5)
tk.Radiobutton(quality_frame, text="HD (1080p)", variable=quality_var, value="hd").pack(side='left', padx=5)
tk.Radiobutton(quality_frame, text="SD (720p)", variable=quality_var, value="sd").pack(side='left', padx=5)
tk.Radiobutton(quality_frame, text="Audio Only", variable=quality_var, value="audio_only").pack(side='left', padx=5)
quality_frame.pack(padx=10, pady=5, anchor='w')

# Folder chooser
folder_var = tk.StringVar(value=get_default_download_folder())
folder_frame = tk.Frame(root)
tk.Label(folder_frame, text="Save to:").pack(side='left')
folder_entry = tk.Entry(folder_frame, textvariable=folder_var, width=40)
folder_entry.pack(side='left', padx=6)
tk.Button(folder_frame, text="Browse...", command=choose_folder, width=8).pack(side='left', padx=2)
tk.Button(folder_frame, text="Open Folder", command=open_last_download_folder, width=10).pack(side='left', padx=2)
folder_frame.pack(padx=10, pady=(8,6))

# Download button
download_button = tk.Button(root, text="Download", command=start_download, bg="#1f3a93", fg="white")
download_button.pack(pady=(6,10))

# Control buttons
control_frame = tk.Frame(root)
pause_button = tk.Button(control_frame, text="Pause", command=pause_download, state='disabled')
pause_button.pack(side='left', padx=5)
resume_button = tk.Button(control_frame, text="Resume", command=resume_download, state='disabled')
resume_button.pack(side='left', padx=5)
cancel_button = tk.Button(control_frame, text="Cancel", command=cancel_download, bg='red', fg='white', state='disabled')
cancel_button.pack(side='left', padx=5)
clear_queue_button = tk.Button(control_frame, text="Clear Queue", command=clear_queue, bg='orange', fg='white')
clear_queue_button.pack(side='left', padx=5)
control_frame.pack(pady=5)

# Queue status
queue_label = tk.Label(root, text="Downloads in queue: 0", fg='blue')
queue_label.pack(pady=5)

# Metadata and progress
meta_label = tk.Label(root, text="Title: \nUploader: ", justify='left')
meta_label.pack(padx=10, anchor='w')

progress_var = tk.DoubleVar(value=0)
progress_bar = ttk.Progressbar(root, length=480, variable=progress_var, maximum=100)
progress_bar.pack(padx=10, pady=(8,4))
progress_label = tk.Label(root, text="0%")
progress_label.pack()

# Footer
tk.Label(root, text="Only download content you have the right to use. Respect copyright laws.", 
         fg='gray', wraplength=500).pack(side='bottom', pady=8)

# Bind Enter key to start download
url_entry.bind('<Return>', lambda e: start_download())

root.mainloop()