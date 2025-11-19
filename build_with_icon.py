import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

def create_simple_icon():
    """Create a simple blue icon with download arrow"""
    try:
        # Create 256x256 image
        img = Image.new('RGB', (256, 256), '#1f3a93')
        draw = ImageDraw.Draw(img)
        
        # Try to use system fonts
        try:
            font = ImageFont.truetype("seguiemj.ttf", 120)
        except:
            try:
                font = ImageFont.truetype("arial.ttf", 120)
            except:
                # Fallback: create a simple arrow shape
                points = [
                    (128, 50),   # Top
                    (80, 150),   # Bottom left
                    (100, 150),  # Notch left
                    (100, 206),  # Stem top left
                    (156, 206),  # Stem top right
                    (156, 150),  # Notch right
                    (176, 150),  # Bottom right
                ]
                draw.polygon(points, fill='white')
                img.save('icon.ico', format='ICO')
                return True
        
        # Draw download emoji
        text = "⬇️"
        bbox = draw.textbbox((0, 0), text, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((256-w)//2, (256-h)//2), text, fill='white', font=font)
        
        img.save('icon.ico', format='ICO')
        print("✅ Custom icon created")
        return True
        
    except Exception as e:
        print(f"❌ Could not create icon: {e}")
        return False

def install_dependencies():
    """Install required packages"""
    print("Installing dependencies...")
    packages = ['pyinstaller', 'yt-dlp', 'pillow']
    for package in packages:
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])
            print(f"✅ {package} installed")
        except subprocess.CalledProcessError:
            print(f"❌ Failed to install {package}")

def build_executable():
    """Build the executable with icon"""
    print("Building executable...")
    
    # Create icon
    icon_created = create_simple_icon()
    
    # Build command
    cmd = [
        'pyinstaller',
        '--onefile',
        '--windowed',
        '--name=Social Media Downloader',
        '--clean',
        '--noconfirm'
    ]
    
    if icon_created and os.path.exists('icon.ico'):
        cmd.append('--icon=icon.ico')
        print("✅ Using custom icon")
    else:
        print("⚠️  Using default Windows icon")
    
    cmd.append('social_media_downloader.py')
    
    try:
        subprocess.check_call(cmd)
        print("✅ Build successful!")
        print("📁 Executable location: dist/Social Media Downloader.exe")
    except subprocess.CalledProcessError as e:
        print(f"❌ Build failed: {e}")

if __name__ == "__main__":
    print("🚀 Building Social Media Downloader...")
    install_dependencies()
    build_executable()
    print("\n🎉 Done! Your executable is ready in the 'dist' folder.")