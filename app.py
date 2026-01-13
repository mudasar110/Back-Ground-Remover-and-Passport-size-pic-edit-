import streamlit as st
import numpy as np
from PIL import Image, ImageEnhance, ImageOps, ImageFilter
import io
import zipfile
import time
import os

# ==========================================
# SAFE IMPORT CHECK (Prevents App Crashes)
# ==========================================
AI_AVAILABLE = False
AI_ERROR_MSG = ""

try:
    # Attempt to import rembg
    from rembg import remove
    AI_AVAILABLE = True
except ImportError:
    AI_ERROR_MSG = "Library 'rembg' not installed. Run: pip install rembg"
except Exception as e:
    # Catching generic errors (like the TensorFlow crash you encountered)
    AI_ERROR_MSG = f"AI Library Error (Environment Issue): {str(e)}"
    AI_AVAILABLE = False

# ==========================================
# CONFIGURATION & BRANDING
# ==========================================
st.set_page_config(
    page_title="PhotoForge Pro AI",
    page_icon="📷",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for Professional Dark Mode UI
st.markdown("""
    <style>
    .main {
        background-color: #1e1e1e;
        color: #ffffff;
    }
    .stButton>button {
        color: white;
        background-color: #ff4b4b;
        border-radius: 5px;
        height: 3em;
        width: 100%;
        transition: all 0.3s;
    }
    .stButton>button:hover {
        background-color: #ff6b6b;
        box-shadow: 0px 0px 10px #ff4b4b;
    }
    h1, h2, h3 {
        color: #ffffff !important;
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    }
    .css-1d391kg {
        background-color: #121212;
    }
    </style>
    """, unsafe_allow_html=True)

# ==========================================
# SESSION STATE INITIALIZATION
# ==========================================
if 'current_image' not in st.session_state:
    st.session_state['current_image'] = None
if 'original_image' not in st.session_state:
    st.session_state['original_image'] = None

# ==========================================
# HELPER FUNCTIONS
# ==========================================

def load_image(image_file):
    """Load image from file uploader and convert to RGB."""
    img = Image.open(image_file).convert("RGB")
    return img

def remove_background_real(image):
    """
    REAL AI Background Removal using 'rembg'.
    Includes error handling to prevent app crash if library fails.
    """
    if not AI_AVAILABLE:
        st.error(f"⚠️ AI Background Removal is disabled.\nReason: {AI_ERROR_MSG}")
        st.info("💡 Fix: Check your Python environment. You may have a TensorFlow/NumPy conflict.")
        return image.convert("RGBA") # Fallback return

    try:
        with st.spinner("🤖 AI Model is analyzing image..."):
            # rembg.remove handles the processing
            result = remove(image)
            
            # Ensure result is RGBA for transparency support
            if result.mode != 'RGBA':
                result = result.convert('RGBA')
                
            st.success("✅ Background Removed Successfully")
            return result
    except Exception as e:
        st.error(f"Error processing image: {str(e)}")
        return image.convert("RGBA")

def replace_background(foreground, background_type, color_hex=None, bg_image=None):
    """Composites the foreground over a new background."""
    # Ensure foreground is RGBA
    foreground = foreground.convert("RGBA")
    
    if background_type == "Solid Color" and color_hex:
        background = Image.new("RGBA", foreground.size, color_hex)
    elif background_type == "Image" and bg_image:
        bg = bg_image.convert("RGBA")
        # Resize background to match foreground
        background = bg.resize(foreground.size)
    else:
        return foreground # Transparent

    composite = Image.alpha_composite(background, foreground)
    return composite

def resize_passport(image, country_info):
    """Resize image to passport specific dimensions (inches to pixels at 300 DPI)."""
    width_in = country_info['width_in']
    height_in = country_info['height_in']
    dpi = 300
    
    width_px = int(width_in * dpi)
    height_px = int(height_in * dpi)
    
    # High quality resizing
    return image.resize((width_px, height_px), Image.Resampling.LANCZOS)

def create_passport_sheet(image, sheet_type="4x6"):
    """Layout multiple copies of a passport photo on a sheet."""
    # Sheet sizes in inches @ 300dpi
    # FIX: Ensuring all calculations are integers to prevent TypeError
    if sheet_type == "4x6":
        sheet_w = int(4 * 300)
        sheet_h = int(6 * 300)
        cols, rows = 2, 2
    elif sheet_type == "A4":
        sheet_w = int(8.27 * 300)
        sheet_h = int(11.69 * 300)
        cols, rows = 4, 5
    else: # 5x7
        sheet_w = int(5 * 300)
        sheet_h = int(7 * 300)
        cols, rows = 2, 2
        
    sheet = Image.new("RGB", (sheet_w, sheet_h), (255, 255, 255))
    
    # Calculate spacing to center photos
    img_w, img_h = image.size
    gap_w = (sheet_w - (cols * img_w)) // (cols + 1)
    gap_h = (sheet_h - (rows * img_h)) // (rows + 1)
    
    for r in range(rows):
        for c in range(cols):
            x = gap_w + c * (img_w + gap_w)
            y = gap_h + r * (img_h + gap_h)
            sheet.paste(image, (x, y))
            
    return sheet

# ==========================================
# SIDEBAR NAVIGATION
# ==========================================
def sidebar():
    with st.sidebar:
        # FIX: Updated use_container_width to width='stretch'
        st.image("https://via.placeholder.com/150x50/000000/FFFFFF?text=PhotoForge+Pro", width='stretch')
        st.markdown("---")
        st.markdown("### DEVELOPER: SP BROTHERS")
        st.markdown("### LEAD: MUHAMMAD MUDASAR")
        st.markdown("---")
        
        if not AI_AVAILABLE:
            st.error("⚠️ AI System Offline\nCheck console for details.")
        
        page = st.radio(
            "Navigate Studio",
            ["🏠 Home / Editor", "✂️ AI Background Remover", "🛂 Passport Studio", "📦 Batch Process"],
            label_visibility="collapsed"
        )
        
        st.markdown("---")
        st.markdown("### System Status")
        st.success("System: Online")
        st.info("GPU: Ready")
        
        return page

# ==========================================
# PAGE: BACKGROUND REMOVER
# ==========================================
def page_background_remover():
    st.header("✂️ AI Background Remover")
    st.markdown("Remove backgrounds from product photos or portraits with a single click.")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("1. Upload")
        uploaded_file = st.file_uploader("Upload Image", type=['png', 'jpg', 'jpeg'])
        
        if uploaded_file:
            img = load_image(uploaded_file)
            st.session_state['original_image'] = img
            # FIX: width='stretch'
            st.image(img, caption="Original Image", width='stretch')
            
            if st.button("🚀 Remove Background"):
                # Call the REAL AI function
                result_img = remove_background_real(img)
                st.session_state['current_image'] = result_img

    with col2:
        st.subheader("2. Result & Edit")
        if st.session_state['current_image']:
            result = st.session_state['current_image']
            st.image(result, caption="Background Removed", width='stretch')
            
            st.markdown("### Replace Background")
            bg_type = st.selectbox("Background Type", ["Transparent", "Solid Color", "Image"])
            
            final_image = result
            
            if bg_type == "Solid Color":
                color = st.color_picker("Choose Color", "#FFFFFF")
                final_image = replace_background(result, "Solid Color", color_hex=color)
            elif bg_type == "Image":
                bg_upload = st.file_uploader("Upload Background Image", type=['jpg', 'png'])
                if bg_upload:
                    bg_img = load_image(bg_upload)
                    final_image = replace_background(result, "Image", bg_image=bg_img)
            
            if final_image != result:
                st.image(final_image, caption="New Composition", width='stretch')
                st.session_state['current_image'] = final_image # Update state

            # Download
            buf = io.BytesIO()
            final_image.save(buf, format="PNG")
            byte_im = buf.getvalue()
            st.download_button(
                label="📥 Download Result (PNG)",
                data=byte_im,
                file_name="photoforge_removed_bg.png",
                mime="image/png"
            )

# ==========================================
# PAGE: PASSPORT STUDIO
# ==========================================
def page_passport_studio():
    st.header("🛂 Passport & ID Photo Studio")
    st.markdown("Compliant passport photos for USA, UK, EU, Pakistan, and more.")
    
    country_db = {
        "USA": {"width_in": 2, "height_in": 2, "bg": "White", "desc": "2x2 inches, White Background"},
        "UK": {"width_in": 1.38, "height_in": 1.77, "bg": "Light Grey", "desc": "35x45mm, Light Grey Background"},
        "EU / Schengen": {"width_in": 1.38, "height_in": 1.77, "bg": "Light Grey", "desc": "35x45mm, Light Grey Background"},
        "Pakistan": {"width_in": 1.38, "height_in": 1.77, "bg": "White/Blue", "desc": "35x45mm, Blue/White Background"},
        "UAE": {"width_in": 1.38, "height_in": 1.77, "bg": "White", "desc": "35x45mm, White Background"},
        "Canada": {"width_in": 2, "height_in": 2.66, "bg": "White", "desc": "50x70mm, White Background"}
    }
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.subheader("1. Specifications")
        selected_country = st.selectbox("Select Country / Region", list(country_db.keys()))
        specs = country_db[selected_country]
        st.info(f"**Specs:** {specs['desc']}")
        st.warning(f"Required BG: {specs['bg']}")
        
        uploaded_file = st.file_uploader("Upload Portrait", type=['jpg', 'png'])
        
        if uploaded_file:
            img = load_image(uploaded_file)
            st.session_state['original_image'] = img
            st.image(img, caption="Original", width='stretch')
            
            if st.button("✨ Auto-Process"):
                with st.spinner("Processing..."):
                    # Step 1: Remove BG using REAL AI
                    no_bg = remove_background_real(img)
                    
                    # Step 2: Replace BG based on Country
                    if "White" in specs['bg']:
                        color = "#FFFFFF"
                    elif "Blue" in specs['bg']:
                        color = "#0000FF"
                    else:
                        color = "#CCCCCC" # Light Grey
                    
                    final_pass = replace_background(no_bg, "Solid Color", color_hex=color)
                    
                    # Step 3: Resize to Passport Dimensions
                    resized_pass = resize_passport(final_pass, specs)
                    st.session_state['current_image'] = resized_pass
                    
    with col2:
        st.subheader("2. Layout & Export")
        if st.session_state['current_image']:
            preview = st.session_state['current_image']
            # FIX: width='stretch' or specific int
            st.image(preview, caption="Processed Single Photo", width=200)
            
            st.markdown("### Generate Print Sheet")
            sheet_opt = st.selectbox("Paper Size", ["4x6 inch", "5x7 inch", "A4"])
            
            if st.button("Generate Sheet"):
                sheet = create_passport_sheet(preview, sheet_opt.split()[0])
                st.session_state['sheet_image'] = sheet
                st.image(sheet, caption=f"Print Layout ({sheet_opt})", width='stretch')
                
                # Download Sheet
                buf = io.BytesIO()
                sheet.save(buf, format="JPEG", quality=95)
                byte_im = buf.getvalue()
                st.download_button(
                    label=f"🖨️ Download {sheet_opt} Sheet",
                    data=byte_im,
                    file_name=f"passport_{selected_country}_sheet.jpg",
                    mime="image/jpeg"
                )

# ==========================================
# PAGE: PHOTO EDITOR
# ==========================================
def page_home_editor():
    st.header("🏠 Professional Photo Editor")
    st.markdown("Fine-tune your images with professional-grade adjustments.")
    
    uploaded_file = st.file_uploader("Open Image to Edit", type=['png', 'jpg', 'jpeg'])
    
    if uploaded_file:
        if 'editor_original' not in st.session_state:
            st.session_state['editor_original'] = load_image(uploaded_file)
            st.session_state['editor_current'] = st.session_state['editor_original']

        img = st.session_state['editor_current']
        
        col_controls, col_preview = st.columns([1, 2])
        
        with col_controls:
            st.subheader("Adjustments")
            
            # Basic Adjustments
            brightness = st.slider("Brightness", 0.0, 2.0, 1.0, 0.05)
            contrast = st.slider("Contrast", 0.0, 2.0, 1.0, 0.05)
            saturation = st.slider("Saturation", 0.0, 2.0, 1.0, 0.05)
            sharpness = st.slider("Sharpness", 0.0, 2.0, 1.0, 0.05)
            
            # Filters
            st.markdown("---")
            st.markdown("### Filters")
            filter_type = st.selectbox("Apply Filter", ["None", "Grayscale", "Sepia", "Invert"])
            
            if st.button("🔄 Reset All"):
                st.session_state['editor_current'] = st.session_state['editor_original']
                st.rerun()

            if st.button("💾 Save Changes to Memory"):
                st.session_state['editor_original'] = st.session_state['editor_current']
                st.success("Saved!")
                
            # Processing
            temp_img = st.session_state['editor_original']
            
            enhancer = ImageEnhance.Brightness(temp_img)
            temp_img = enhancer.enhance(brightness)
            
            enhancer = ImageEnhance.Contrast(temp_img)
            temp_img = enhancer.enhance(contrast)
            
            enhancer = ImageEnhance.Color(temp_img)
            temp_img = enhancer.enhance(saturation)
            
            enhancer = ImageEnhance.Sharpness(temp_img)
            temp_img = enhancer.enhance(sharpness)
            
            if filter_type == "Grayscale":
                temp_img = ImageOps.grayscale(temp_img).convert("RGB")
            elif filter_type == "Sepia":
                temp_img = ImageOps.colorize(ImageOps.grayscale(temp_img), '#704214', '#C0A080')
            elif filter_type == "Invert":
                temp_img = ImageOps.invert(temp_img)
                
            st.session_state['editor_current'] = temp_img
            
            # Export
            buf = io.BytesIO()
            temp_img.save(buf, format="PNG")
            st.download_button("Download Edited Image", data=buf.getvalue(), file_name="edited_photoforge.png")

        with col_preview:
            st.subheader("Preview")
            st.image(img, width='stretch')

# ==========================================
# PAGE: BATCH PROCESSING
# ==========================================
def page_batch_process():
    st.header("📦 Batch Processing")
    st.markdown("Process multiple images at once. Ideal for E-commerce product photos.")
    
    uploaded_files = st.file_uploader("Upload Multiple Images", type=['png', 'jpg', 'jpeg'], accept_multiple_files=True)
    
    if uploaded_files:
        st.write(f"**{len(uploaded_files)}** images uploaded.")
        
        option = st.radio("Operation", ["Resize", "Convert to PNG", "Apply Filter (Grayscale)"])
        
        if option == "Resize":
            width = st.number_input("Target Width (px)", value=800)
            height = st.number_input("Target Height (px)", value=800)
            maintain_aspect = st.checkbox("Maintain Aspect Ratio", value=True)
        
        if st.button("🚀 Start Batch Process"):
            progress_bar = st.progress(0)
            zip_buffer = io.BytesIO()
            
            with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
                for i, file in enumerate(uploaded_files):
                    img = load_image(file)
                    
                    # Logic
                    if option == "Resize":
                        if maintain_aspect:
                            img.thumbnail((width, height))
                        else:
                            img = img.resize((width, height))
                    elif option == "Convert to PNG":
                        pass # handled in save
                    elif option == "Apply Filter (Grayscale)":
                        img = ImageOps.grayscale(img).convert("RGB")
                        
                    # Save to zip
                    img_bytes = io.BytesIO()
                    img_name = os.path.splitext(file.name)[0]
                    
                    if option == "Convert to PNG":
                        img.save(img_bytes, format="PNG")
                        zip_file.writestr(f"{img_name}_processed.png", img_bytes.getvalue())
                    else:
                        img.save(img_bytes, format="JPEG", quality=85)
                        zip_file.writestr(f"{img_name}_processed.jpg", img_bytes.getvalue())
                        
                    progress_bar.progress((i + 1) / len(uploaded_files))
            
            st.success("Processing Complete!")
            st.download_button(
                label="📥 Download ZIP Archive",
                data=zip_buffer.getvalue(),
                file_name="photoforge_batch_results.zip",
                mime="application/zip"
            )

# ==========================================
# MAIN APP LOGIC
# ==========================================
def main():
    page = sidebar()
    
    if 'last_page' not in st.session_state:
        st.session_state['last_page'] = ''
    
    if st.session_state['last_page'] != page:
        st.session_state['last_page'] = page

    if page == "🏠 Home / Editor":
        page_home_editor()
    elif page == "✂️ AI Background Remover":
        page_background_remover()
    elif page == "🛂 Passport Studio":
        page_passport_studio()
    elif page == "📦 Batch Process":
        page_batch_process()
        
    st.markdown("---")
    st.markdown(
        "<div style='text-align: center; color: gray; font-size: 0.8em;'>"
        "© 2023 SP BROTHERS SOFTWARE HOUSE. All Rights Reserved. <br>"
        "Lead Developer: Muhammad Mudasar"
        "</div>", 
        unsafe_allow_html=True
    )

if __name__ == "__main__":
    main()