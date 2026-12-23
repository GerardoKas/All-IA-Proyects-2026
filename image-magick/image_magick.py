import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
import logging
import os
from wand.image import Image as WandImage
from wand.drawing import Drawing
from wand.color import Color
import tempfile
import shutil
import json
from tkinterdnd2 import TkinterDnD, DND_FILES, DND_ALL

APP_DIR = os.environ.get("APP_DIR") or os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(
    filename=os.path.join(APP_DIR, "image_magick.log"),
    filemode="w",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logging.info("Aplicacion iniciada")

import atexit as _atexit_app
import sys as _sys_app

_APP_STATE = {"fatal": False}


def _excepthook_app(exc_type, exc, tb):
    _APP_STATE["fatal"] = True
    logging.error("Error fatal no controlado", exc_info=(exc_type, exc, tb))


_sys_app.excepthook = _excepthook_app


def _log_shutdown_app():
    modo = "error fatal" if _APP_STATE["fatal"] else "cierre normal"
    logging.info(f"Aplicacion cerrada: {modo}")


_atexit_app.register(_log_shutdown_app)

class CTkWithDND(ctk.CTk, TkinterDnD.DnDWrapper):
    """CustomTkinter window with drag and drop support using Method 1 - Multiple Inheritance"""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.TkdndVersion = TkinterDnD._require(self)
        print("CustomTkinter with tkinterdnd2 initialized successfully!")

class ImageMagickApp:
    def __init__(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        
        self.root = CTkWithDND()
        self.root.title("ImageMagick")
        
        # Get screen dimensions and set window to almost fullscreen
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        # Leave margins for window decorations
        window_width = screen_width - 220
        window_height = screen_height - 220
        
        self.root.geometry(f"{window_width}x{window_height}+110+110")
        self.root.state('zoomed')  # Maximize window
        
        self.current_image_path = None
        self.processed_image_path = None
        self.preview_images = []
        
        # Store PIL images for thumbnail processing
        self.original_pil_image = None
        self.processed_pil_image = None
        
        # Undo functionality
        self.effect_history = []  # Store previous effect states
        self.max_history = 10  # Maximum number of undo steps
        
        # Zoom functionality
        self.original_zoom_level = 1.0  # Zoom level for original image
        self.processed_zoom_level = 1.0  # Zoom level for processed image
        self.base_size = 420  # Base display size
        self.min_zoom = 0.1   # Minimum zoom level (10%)
        self.max_zoom = 8.0   # Maximum zoom level (800%)
        self.zoom_step = 0.05  # Zoom step per key press (5%)
        
        # Viewport functionality (for cropping zoomed images)
        self.original_viewport_x = 0  # X position of viewport for original image
        self.original_viewport_y = 0  # Y position of viewport for original image
        self.processed_viewport_x = 0  # X position of viewport for processed image
        self.processed_viewport_y = 0  # Y position of viewport for processed image
        self.viewport_size = 420  # Default viewport size (will be updated dynamically)
        self.dynamic_viewport = True  # Flag to enable dynamic viewport sizing
        
        # Effects will be loaded from efectos.json file
        self.effects_definitions = {}
        
        # Check and create default effects file if it doesn't exist
        self.create_default_effects_file()
        
        self.setup_ui()
        
    def create_default_effects_file(self):
        """Create efectos.json with default effects or load existing effects"""
        efectos_file = "efectos.json"
        
        if os.path.exists(efectos_file):
            # Load existing effects and replace defaults
            try:
                with open(efectos_file, 'r', encoding='utf-8') as f:
                    loaded_effects = json.load(f)
                
                # Replace effects_definitions with loaded effects
                if "effects" in loaded_effects:
                    self.effects_definitions = {}
                    for effect_key, effect_data in loaded_effects["effects"].items():
                        print(f"Loading effect: {effect_key}")
                        self.effects_definitions[effect_key] = {
                            "name": effect_data.get("name", effect_key),
                            "command": effect_data.get("command", ""),
                            "parameters": effect_data.get("parameters", {}),
                            "description": effect_data.get("description", "")
                        }
                        
                        # Add parameter_ranges if available in JSON, otherwise use empty dict
                        if "parameter_ranges" in effect_data:
                            self.effects_definitions[effect_key]["parameters"] = effect_data["parameter_ranges"]
                    
                    print(f"Total effects loaded: {len(self.effects_definitions)}")
                    print(f"Available effects: {list(self.effects_definitions.keys())}")
                
                print(f"Loaded effects from: {efectos_file}")
                
            except Exception as e:
                print(f"Warning: Failed to load effects file, using defaults: {str(e)}")
                # If loading fails, create default file
                self._create_default_file(efectos_file)
        else:
            # Create default effects file
            self._create_default_file(efectos_file)
    
    def _create_default_file(self, efectos_file):
        """Helper method to create default effects file"""
        try:
            # Since we don't have default effects in code, create minimal structure
            default_effects_data = {
                "metadata": {
                    "app_name": "ImageMagick Effects Studio",
                    "version": "1.0",
                    "description": "Default effects configuration",
                    "created_at": None
                },
                "effects": {}
            }
            
            # Add timestamp
            import datetime
            default_effects_data["metadata"]["created_at"] = datetime.datetime.now().isoformat()
            
            # Save to efectos.json
            with open(efectos_file, 'w', encoding='utf-8') as f:
                json.dump(default_effects_data, f, indent=2, ensure_ascii=False)
            
            print(f"Created empty effects file: {efectos_file}")
            print("Warning: No effects available. Please add effects to efectos.json")
            
        except Exception as e:
            print(f"Warning: Failed to create default effects file: {str(e)}")
        
    def _set_status(self, msg: str):
        """Actualiza la barra de estado inferior."""
        try:
            self.status_var.set(msg)
        except Exception:
            pass

    def setup_ui(self):
        # Barra de estado: proceso activo (siempre visible)
        self.status_var = tk.StringVar(value="Listo")
        ctk.CTkLabel(self.root, textvariable=self.status_var, anchor="w",
                     height=26).pack(side="bottom", fill="x")

        # Main container
        main_container = ctk.CTkFrame(self.root)
        main_container.pack(fill="both", expand=True, padx=10, pady=10)
        
        # Left panel - Image display
        left_panel = ctk.CTkFrame(main_container, fg_color="transparent")
        left_panel.pack(side="left", fill="both", expand=True, padx=10)
        
        # Images container - minimal frame
        images_container = ctk.CTkFrame(left_panel, fg_color="transparent")
        images_container.pack(pady=5, fill="both", expand=True)
        
        # Minimal zoom indicator
        self.zoom_label = ctk.CTkLabel(images_container, text="100%", 
                                      font=ctk.CTkFont(size=10))
        self.zoom_label.pack(anchor="w", padx=5)
        
        # Hourglass icon (hidden by default)
        self.hourglass_label = ctk.CTkLabel(images_container, text="Processing... ", 
                                           font=ctk.CTkFont(size=10), text_color="orange")
        self.hourglass_label.pack(anchor="w", padx=5)
        self.hourglass_label.pack_forget()  # Initially hidden
        
        # Images row - minimal layout
        images_row = ctk.CTkFrame(images_container, fg_color="transparent")
        images_row.pack(fill="both", expand=True)
        
        # Original image - minimal frame
        original_frame = ctk.CTkFrame(images_row, fg_color="transparent")
        original_frame.pack(side="left", fill="both", expand=True, padx=(0, 2))
        
        self.original_label = ctk.CTkLabel(original_frame, text="", 
                                         text_color="gray", width=400, height=400)
        self.original_label.pack(padx=2, pady=2)
        
        # Processed image - minimal frame
        processed_frame = ctk.CTkFrame(images_row, fg_color="transparent")
        processed_frame.pack(side="right", fill="both", expand=True, padx=(2, 0))
        
        self.processed_label = ctk.CTkLabel(processed_frame, text="", 
                                            text_color="gray", width=400, height=400)
        self.processed_label.pack(padx=2, pady=2)
        
        # Minimal file controls
        file_frame = ctk.CTkFrame(left_panel, fg_color="transparent")
        file_frame.pack(fill="x", pady=5)
        
        # Essential buttons only
        self.load_btn = ctk.CTkButton(file_frame, text="Load", 
                                      command=self.load_image, width=60, height=30)
        self.load_btn.pack(side="left", padx=2)
        
        self.save_btn = ctk.CTkButton(file_frame, text="Save", 
                                      command=self.save_image, width=60, height=30)
        self.save_btn.pack(side="left", padx=2)
        
        self.undo_btn = ctk.CTkButton(file_frame, text="Undo", 
                                      command=self.undo_last_effect, width=60, height=30)
        self.undo_btn.pack(side="left", padx=2)
        
        self.reset_btn = ctk.CTkButton(file_frame, text="Reset", 
                                       command=self.reset_image, width=60, height=30)
        self.reset_btn.pack(side="left", padx=2)
        
        # Right panel - Effects - minimal design
        right_panel = ctk.CTkFrame(main_container, width=300, fg_color="transparent")
        right_panel.pack(side="right", fill="y", padx=5)
        right_panel.pack_propagate(False)
        
        # Minimal effects title
        effects_title = ctk.CTkLabel(right_panel, text="Effects", 
                                    font=ctk.CTkFont(size=14, weight="normal"))
        effects_title.pack(pady=5)
        
        # Scrollable frame for effects - minimal
        effects_scroll = ctk.CTkScrollableFrame(right_panel, width=280, height=600)
        effects_scroll.pack(padx=5, pady=2, fill="both", expand=True)
        
        # Create UI dynamically from loaded effects
        self.effect_sliders = {}
        self.effect_buttons = {}
        self.effect_value_labels = {}  # Store value labels for effects
        
        # Create all effects in one minimal list
        self._create_minimal_effect_ui(effects_scroll, self.effects_definitions)
        
        # Bind keyboard events for zoom and pan functionality
        self.root.bind('<Control-plus>', self.zoom_in)
        self.root.bind('<Control-equal>', self.zoom_in)  # Also handle = key
        self.root.bind('<Control-minus>', self.zoom_out)
        self.root.bind('<Control-0>', self.reset_zoom)  # Reset zoom with Ctrl+0
        
        # Pan functionality with arrow keys
        self.root.bind('<Left>', self.pan_left)
        self.root.bind('<Right>', self.pan_right)
        self.root.bind('<Up>', self.pan_up)
        self.root.bind('<Down>', self.pan_down)
        
        # Setup drag and drop
        self.setup_drag_drop()
    
    def _create_minimal_effect_ui(self, parent_frame, effects_dict):
        """Create minimal UI elements for effects dynamically"""
        for effect_key, effect_def in effects_dict.items():
            # Minimal effect frame
            effect_frame = ctk.CTkFrame(parent_frame, fg_color="transparent")
            effect_frame.pack(fill="x", pady=1)
            
            # Get effect name
            effect_name = effect_def.get("name", effect_key)
            
            # Get parameters
            parameters = effect_def.get("parameters", {})
            
            if parameters:
                # Create compact row with name, slider, value, and apply button
                name_label = ctk.CTkLabel(effect_frame, text=effect_name, 
                                       font=ctk.CTkFont(size=10), width=80)
                name_label.pack(side="left", padx=2)
                
                # Create slider for first parameter
                param_name = list(parameters.keys())[0]
                param_info = parameters[param_name]
                
                if isinstance(param_info, dict):
                    min_val = param_info.get("min", 0)
                    max_val = param_info.get("max", 100)
                    default_val = param_info.get("default", 0)
                else:
                    min_val = 0
                    max_val = 100
                    default_val = param_info
                
                # Compact slider
                slider = ctk.CTkSlider(effect_frame, from_=min_val, to=max_val, 
                                    width=80, height=20)
                slider.set(default_val)
                slider.pack(side="left", padx=2)
                
                # Value label
                value_label = ctk.CTkLabel(effect_frame, text=str(default_val), 
                                         font=ctk.CTkFont(size=11), width=30)
                value_label.pack(side="left", padx=1)
                
                # Store slider and value label references
                self.effect_sliders[effect_key] = slider
                self.effect_value_labels[effect_key] = value_label
                
                # Add command to update value label when slider changes
                slider.configure(command=lambda value, ek=effect_key: self.update_effect_value(ek, value))
                
                # Add right-click event to reset slider to default value
                def reset_slider_on_right_click(event, ek=effect_key, dv=default_val, sl=slider, vl=value_label):
                    sl.set(dv)
                    vl.configure(text=str(dv))
                    self.update_effect_value(ek, dv)
                
                slider.bind("<Button-3>", reset_slider_on_right_click)
                
                # Compact apply button
                apply_btn = ctk.CTkButton(effect_frame, text="Apply", 
                                       command=lambda k=effect_key: self.apply_effect(k),
                                       width=45, height=20)
                apply_btn.pack(side="right", padx=2)
                
                # Store button reference
                self.effect_buttons[effect_key] = apply_btn
            else:
                # Effect without parameters - just name and apply button
                name_label = ctk.CTkLabel(effect_frame, text=effect_name, 
                                       font=ctk.CTkFont(size=10), width=120)
                name_label.pack(side="left", padx=2)
                
                apply_btn = ctk.CTkButton(effect_frame, text="Apply", 
                                       command=lambda k=effect_key: self.apply_effect(k),
                                       width=50, height=20)
                apply_btn.pack(side="right", padx=2)
                
                self.effect_sliders[effect_key] = None
                self.effect_value_labels[effect_key] = None
                self.effect_buttons[effect_key] = apply_btn
    
    def update_window_title(self, filename=None):
        """Update window title with application name and current filename"""
        import os
        if filename:
            # Extract just the filename from the full path
            basename = os.path.basename(filename)
            self.root.title(f"ImageMagick - {basename}")
        else:
            self.root.title("ImageMagick")
    
    def update_effect_value(self, effect_key, value):
        """Update the value label for an effect when its slider changes"""
        try:
            if effect_key in self.effect_value_labels and self.effect_value_labels[effect_key]:
                # Format the value based on the effect type
                if effect_key in ['brightness', 'contrast']:
                    formatted_value = f"{int(value)}"
                elif effect_key == 'saturation':
                    formatted_value = f"{int(value)}"
                elif effect_key in ['red_channel', 'green_channel', 'blue_channel']:
                    formatted_value = f"{int(value)}"
                elif effect_key == 'hue_rotation':
                    formatted_value = f"{int(value)}"
                elif effect_key in ['blur', 'charcoal']:
                    formatted_value = f"{value:.1f}"
                elif effect_key in ['oil_paint', 'median']:
                    formatted_value = f"{int(value)}"
                elif effect_key == 'gamma':
                    formatted_value = f"{value:.2f}"
                elif effect_key == 'sharpen':
                    formatted_value = f"{int(value)}"
                elif effect_key == 'vignette':
                    formatted_value = f"{value:.2f}"
                elif effect_key in ['solarize', 'threshold']:
                    formatted_value = f"{int(value)}"
                elif effect_key == 'posterize':
                    formatted_value = f"{int(value)}"
                else:
                    formatted_value = f"{int(value)}"
                
                self.effect_value_labels[effect_key].configure(text=formatted_value)
        except Exception as e:
            print(f"Error updating effect value: {str(e)}")
    
    def _create_effect_ui(self, parent_frame, effects_dict):
        """Create UI elements for effects dynamically"""
        for effect_key, effect_def in effects_dict.items():
            effect_frame = ctk.CTkFrame(parent_frame)
            effect_frame.pack(fill="x", padx=5, pady=2)
            
            # Create label
            effect_name = effect_def.get("name", effect_key)
            ctk.CTkLabel(effect_frame, text=f"{effect_name}:").pack(side="left", padx=5)
            
            # Get parameters and their ranges
            parameters = effect_def.get("parameters", {})
            
            if parameters:
                # Create slider for first parameter (simplified for now)
                param_name = list(parameters.keys())[0]
                param_info = parameters[param_name]
                
                if isinstance(param_info, dict):
                    min_val = param_info.get("min", 0)
                    max_val = param_info.get("max", 100)
                    default_val = param_info.get("default", 0)
                    steps = param_info.get("steps", 20)
                else:
                    min_val = 0
                    max_val = 100
                    default_val = param_info
                    steps = 20
                
                # Create slider
                slider = ctk.CTkSlider(effect_frame, from_=min_val, to=max_val, 
                                    number_of_steps=steps)
                slider.set(default_val)
                slider.pack(side="left", padx=5, fill="x", expand=True)
                
                # Store slider reference
                self.effect_sliders[effect_key] = slider
                
                # Add right-click event to reset slider to default value
                def reset_slider_on_right_click(event, ek=effect_key, dv=default_val, sl=slider):
                    sl.set(dv)
                    self.update_effect_value(ek, dv)
                
                slider.bind("<Button-3>", reset_slider_on_right_click)
            else:
                # No parameters, just create button
                dummy_label = ctk.CTkLabel(effect_frame, text="").pack(side="left", padx=5)
                self.effect_sliders[effect_key] = None
            
            # Create apply button
            apply_btn = ctk.CTkButton(effect_frame, text="Apply", 
                                   command=lambda k=effect_key: self.apply_effect(k))
            apply_btn.pack(side="right", padx=5)
            
            # Store button reference
            self.effect_buttons[effect_key] = apply_btn
    
    def zoom_in(self, event=None):
        """Zoom in on images"""
        try:
            if self.original_pil_image:
                self.original_zoom_level = min(self.original_zoom_level + self.zoom_step, self.max_zoom)
            if self.processed_pil_image:
                self.processed_zoom_level = min(self.processed_zoom_level + self.zoom_step, self.max_zoom)
            self.display_both_images()
            self.show_zoom_info()
        except Exception as e:
            print(f"Error zooming in: {str(e)}")
            # Reset to safe zoom level
            self.original_zoom_level = 1.0
            self.processed_zoom_level = 1.0
            self.display_both_images()
    
    def zoom_out(self, event=None):
        """Zoom out on images"""
        try:
            if self.original_pil_image:
                self.original_zoom_level = max(self.original_zoom_level - self.zoom_step, self.min_zoom)
            if self.processed_pil_image:
                self.processed_zoom_level = max(self.processed_zoom_level - self.zoom_step, self.min_zoom)
            self.display_both_images()
            self.show_zoom_info()
        except Exception as e:
            print(f"Error zooming out: {str(e)}")
            # Reset to safe zoom level
            self.original_zoom_level = 1.0
            self.processed_zoom_level = 1.0
            self.display_both_images()
    
    def reset_zoom(self, event=None):
        """Reset zoom to default level"""
        try:
            self.original_zoom_level = 1.0
            self.processed_zoom_level = 1.0
            self.display_both_images()
            self.show_zoom_info()
        except Exception as e:
            print(f"Error resetting zoom: {str(e)}")
    
    def pan_left(self, event=None):
        """Pan viewport to the left"""
        if self.original_pil_image:
            self.original_viewport_x = max(0, self.original_viewport_x - 20)
        if self.processed_pil_image:
            self.processed_viewport_x = max(0, self.processed_viewport_x - 20)
        self.display_both_images()
    
    def pan_right(self, event=None):
        """Pan viewport to the right"""
        if self.original_pil_image:
            max_x = max(0, int(self.original_pil_image.width * self.original_zoom_level - self.viewport_size))
            self.original_viewport_x = min(max_x, self.original_viewport_x + 20)
        if self.processed_pil_image:
            max_x = max(0, int(self.processed_pil_image.width * self.processed_zoom_level - self.viewport_size))
            self.processed_viewport_x = min(max_x, self.processed_viewport_x + 20)
        self.display_both_images()
    
    def pan_up(self, event=None):
        """Pan viewport up"""
        if self.original_pil_image:
            self.original_viewport_y = max(0, self.original_viewport_y - 20)
        if self.processed_pil_image:
            self.processed_viewport_y = max(0, self.processed_viewport_y - 20)
        self.display_both_images()
    
    def pan_down(self, event=None):
        """Pan viewport down"""
        if self.original_pil_image:
            max_y = max(0, int(self.original_pil_image.height * self.original_zoom_level - self.viewport_size))
            self.original_viewport_y = min(max_y, self.original_viewport_y + 20)
        if self.processed_pil_image:
            max_y = max(0, int(self.processed_pil_image.height * self.processed_zoom_level - self.viewport_size))
            self.processed_viewport_y = min(max_y, self.processed_viewport_y + 20)
        self.display_both_images()
    
    def update_viewport_size(self, pil_image):
        """Update viewport size based on image dimensions (max 400x400)"""
        if pil_image is None or not self.dynamic_viewport:
            return
        
        # Calculate the maximum size that fits within 400x400 while maintaining aspect ratio
        max_size = 400
        image_ratio = pil_image.width / pil_image.height
        
        if image_ratio > 1:  # Landscape image
            new_width = max_size
            new_height = int(max_size / image_ratio)
        else:  # Portrait or square image
            new_height = max_size
            new_width = int(max_size * image_ratio)
        
        # Ensure minimum size
        new_width = max(new_width, 100)
        new_height = max(new_height, 100)
        
        # Update viewport size (use square viewport for simplicity)
        viewport_dim = max(new_width, new_height)
        self.viewport_size = min(viewport_dim, max_size)
        
        # Update label sizes
        self.update_label_sizes()
    
    def update_label_sizes(self):
        """Update image label sizes based on current viewport size"""
        try:
            self.original_label.configure(width=self.viewport_size, height=self.viewport_size)
            self.processed_label.configure(width=self.viewport_size, height=self.viewport_size)
        except:
            pass  # Labels might not exist yet during initialization
    
    def calculate_fit_to_viewport_zoom(self, pil_image):
        """Calculate zoom level to fit entire image in viewport"""
        if pil_image is None:
            return 1.0
        
        # Calculate zoom needed to fit image in viewport
        width_ratio = self.viewport_size / pil_image.width
        height_ratio = self.viewport_size / pil_image.height
        
        # Use the smaller ratio to ensure entire image fits
        fit_zoom = min(width_ratio, height_ratio)
        
        return fit_zoom
    
    def show_zoom_info(self):
        """Display current zoom level information"""
        zoom_percent = int(self.original_zoom_level * 100)
        # Update the zoom label in the UI
        self.zoom_label.configure(text=f"Zoom: {zoom_percent}%")
        print(f"Zoom: {zoom_percent}%")
    
    def apply_effect(self, effect_key):
        """Generic effect application method"""
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        if effect_key not in self.effects_definitions:
            messagebox.showerror("Error", f"Effect {effect_key} not found")
            return
            
        try:
            logging.info("Aplicando efecto: %s", effect_key)
            self._set_status(f"Aplicando efecto: {effect_key}...")
            # Show hourglass cursor and icon
            self.root.configure(cursor="watch")
            self.hourglass_label.pack(anchor="w", padx=5, pady=(2, 0))
            self.root.update()  # Force update to show cursor and icon immediately
            
            # Save current state to history before applying new effect
            self.save_to_history()
            
            effect_def = self.effects_definitions[effect_key]
            
            # Apply effect based on effect type - work on processed image to allow cumulative effects
            if effect_key == "blur" or effect_key == "blurred":
                from PIL import ImageFilter
                radius = self.effect_sliders[effect_key].get()
                if radius > 0:
                    self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.GaussianBlur(radius=radius))
            
            elif effect_key == "brightness":
                from PIL import ImageEnhance
                brightness_value = self.effect_sliders[effect_key].get()
                if brightness_value != 0:
                    enhancer = ImageEnhance.Brightness(self.processed_pil_image)
                    factor = 1.0 + (brightness_value / 100.0)
                    self.processed_pil_image = enhancer.enhance(factor)
            
            elif effect_key == "contrast":
                from PIL import ImageEnhance
                contrast_value = self.effect_sliders[effect_key].get()
                if contrast_value != 0:
                    enhancer = ImageEnhance.Contrast(self.processed_pil_image)
                    factor = 1.0 + (contrast_value / 100.0)
                    self.processed_pil_image = enhancer.enhance(factor)
            
            elif effect_key == "saturation":
                from PIL import ImageEnhance
                saturation_value = self.effect_sliders[effect_key].get()
                if saturation_value != 100:
                    enhancer = ImageEnhance.Color(self.processed_pil_image)
                    factor = saturation_value / 100.0
                    self.processed_pil_image = enhancer.enhance(factor)
            
            elif effect_key == "charcoal":
                radius = self.effect_sliders[effect_key].get()
                if radius > 0:
                    self.processed_pil_image = self.processed_pil_image.convert('L')
                    from PIL import ImageFilter
                    self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.FIND_EDGES)
                    self.processed_pil_image = self.processed_pil_image.convert('RGB')
            
            elif effect_key == "oil_paint":
                radius = int(self.effect_sliders[effect_key].get())
                if radius > 1:
                    from PIL import ImageFilter
                    # Ensure filter size is odd (MedianFilter requires odd numbers)
                    filter_size = radius if radius % 2 == 1 else radius + 1
                    self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.MedianFilter(size=filter_size))
            
            elif effect_key == "median":
                radius = int(self.effect_sliders[effect_key].get())
                if radius > 0:
                    from PIL import ImageFilter
                    # Ensure filter size is odd (MedianFilter requires odd numbers)
                    filter_size = radius if radius % 2 == 1 else radius + 1
                    self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.MedianFilter(size=filter_size))
            
            elif effect_key == "sketch":
                self.processed_pil_image = self.processed_pil_image.convert('L')
                from PIL import ImageFilter
                self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.FIND_EDGES)
                self.processed_pil_image = self.processed_pil_image.convert('RGB')
            
            elif effect_key == "emboss":
                from PIL import ImageFilter
                self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.EMBOSS)
            
            elif effect_key == "edge":
                self.processed_pil_image = self.processed_pil_image.convert('L')
                from PIL import ImageFilter
                self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.FIND_EDGES)
                self.processed_pil_image = self.processed_pil_image.convert('RGB')
            
            elif effect_key == "sepia":
                pixels = self.processed_pil_image.load()
                width, height = self.processed_pil_image.size
                
                for x in range(width):
                    for y in range(height):
                        r, g, b = pixels[x, y]
                        tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                        tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                        tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                        pixels[x, y] = (min(255, tr), min(255, tg), min(255, tb))
            
            elif effect_key == "grayscale":
                self.processed_pil_image = self.processed_pil_image.convert('L').convert('RGB')
            
            elif effect_key == "vintage":
                pixels = self.processed_pil_image.load()
                width, height = self.processed_pil_image.size
                
                for x in range(width):
                    for y in range(height):
                        r, g, b = pixels[x, y]
                        tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                        tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                        tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                        pixels[x, y] = (min(255, tr), min(255, tg), min(255, tb))
            
            elif effect_key == "polaroid":
                from PIL import ImageOps
                self.processed_pil_image = ImageOps.expand(self.processed_pil_image, border=20, fill='white')
                pixels = self.processed_pil_image.load()
                width, height = self.processed_pil_image.size
                
                for x in range(width):
                    for y in range(height):
                        r, g, b = pixels[x, y]
                        tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                        tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                        tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                        pixels[x, y] = (min(255, tr), min(255, tg), min(255, tb))
            
            elif effect_key == "gamma":
                radius = self.effect_sliders[effect_key].get()
                if radius > 0:
                    # Apply gamma correction using PIL only (no numpy)
                    gamma = 1.0 / radius
                    pixels = self.processed_pil_image.load()
                    width, height = self.processed_pil_image.size
                    
                    for x in range(width):
                        for y in range(height):
                            r, g, b = pixels[x, y]
                            # Apply gamma correction to each channel
                            r = int(255 * (r / 255.0) ** gamma)
                            g = int(255 * (g / 255.0) ** gamma)
                            b = int(255 * (b / 255.0) ** gamma)
                            pixels[x, y] = (r, g, b)
            
            elif effect_key == "sharpen":
                radius = self.effect_sliders[effect_key].get()
                if radius > 0:
                    # Use ImageMagick via wand for sharpen effect
                    try:
                        with WandImage.from_image(self.processed_pil_image) as wand_img:
                            wand_img.adaptive_sharpen(radius=radius, sigma=2)
                            # Convert back to PIL
                            self.processed_pil_image = Image.frombytes('RGB', 
                                (wand_img.width, wand_img.height), 
                                wand_img.make_blob('RGB'))
                    except Exception as wand_error:
                        # Fallback to PIL sharpen if wand fails
                        from PIL import ImageFilter
                        self.processed_pil_image = self.processed_pil_image.filter(
                            ImageFilter.UnsharpMask(radius=radius, percent=150, threshold=3))
            
            elif effect_key == "red_channel":
                level = self.effect_sliders[effect_key].get()
                if level != 100:
                    pixels = self.processed_pil_image.load()
                    width, height = self.processed_pil_image.size
                    factor = level / 100.0
                    
                    for x in range(width):
                        for y in range(height):
                            r, g, b = pixels[x, y]
                            r = int(min(255, r * factor))
                            pixels[x, y] = (r, g, b)
            
            elif effect_key == "green_channel":
                level = self.effect_sliders[effect_key].get()
                if level != 100:
                    pixels = self.processed_pil_image.load()
                    width, height = self.processed_pil_image.size
                    factor = level / 100.0
                    
                    for x in range(width):
                        for y in range(height):
                            r, g, b = pixels[x, y]
                            g = int(min(255, g * factor))
                            pixels[x, y] = (r, g, b)
            
            elif effect_key == "blue_channel":
                level = self.effect_sliders[effect_key].get()
                if level != 100:
                    pixels = self.processed_pil_image.load()
                    width, height = self.processed_pil_image.size
                    factor = level / 100.0
                    
                    for x in range(width):
                        for y in range(height):
                            r, g, b = pixels[x, y]
                            b = int(min(255, b * factor))
                            pixels[x, y] = (r, g, b)
            
            elif effect_key == "hue_rotation":
                hue = self.effect_sliders[effect_key].get()
                if hue != 100:
                    # Convert HSV to RGB for hue rotation
                    import colorsys
                    pixels = self.processed_pil_image.load()
                    width, height = self.processed_pil_image.size
                    
                    for x in range(width):
                        for y in range(height):
                            r, g, b = pixels[x, y]
                            # Convert RGB to HSV
                            h, s, v = colorsys.rgb_to_hsv(r/255.0, g/255.0, b/255.0)
                            # Rotate hue
                            h = (h * (hue / 100.0)) % 1.0
                            # Convert back to RGB
                            r, g, b = colorsys.hsv_to_rgb(h, s, v)
                            pixels[x, y] = (int(r*255), int(g*255), int(b*255))
            
            elif effect_key == "noise_reduction":
                # Apply simple noise reduction using median filter
                from PIL import ImageFilter
                self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.MedianFilter(size=3))
            
            elif effect_key == "vignette":
                radius = self.effect_sliders[effect_key].get() if self.effect_sliders[effect_key] else 0.5
                sigma = 0.1  # Default sigma
                pixels = self.processed_pil_image.load()
                width, height = self.processed_pil_image.size
                
                # Create vignette effect
                center_x, center_y = width // 2, height // 2
                max_distance = int(min(width, height) * radius)
                
                for x in range(width):
                    for y in range(height):
                        distance = ((x - center_x) ** 2 + (y - center_y) ** 2) ** 0.5
                        if distance < max_distance:
                            vignette_factor = 1.0 - (distance / max_distance) ** 2
                        else:
                            vignette_factor = 0.0
                        
                        r, g, b = pixels[x, y]
                        r = int(r * vignette_factor)
                        g = int(g * vignette_factor)
                        b = int(b * vignette_factor)
                        pixels[x, y] = (r, g, b)
            
            elif effect_key == "invert":
                from PIL import ImageOps
                self.processed_pil_image = ImageOps.invert(self.processed_pil_image.convert('RGB'))
            
            elif effect_key == "solarize":
                threshold = self.effect_sliders[effect_key].get() if self.effect_sliders[effect_key] else 50
                threshold_value = int(255 * (threshold / 100.0))
                pixels = self.processed_pil_image.load()
                width, height = self.processed_pil_image.size
                
                for x in range(width):
                    for y in range(height):
                        r, g, b = pixels[x, y]
                        r = r if r < threshold_value else 255 - r
                        g = g if g < threshold_value else 255 - g
                        b = b if b < threshold_value else 255 - b
                        pixels[x, y] = (r, g, b)
            
            elif effect_key == "posterize":
                levels = self.effect_sliders[effect_key].get() if self.effect_sliders[effect_key] else 4
                pixels = self.processed_pil_image.load()
                width, height = self.processed_pil_image.size
                
                for x in range(width):
                    for y in range(height):
                        r, g, b = pixels[x, y]
                        r = int((r / 255.0) * (levels - 1)) * (255 // (levels - 1))
                        g = int((g / 255.0) * (levels - 1)) * (255 // (levels - 1))
                        b = int((b / 255.0) * (levels - 1)) * (255 // (levels - 1))
                        pixels[x, y] = (r, g, b)
            
            elif effect_key == "threshold":
                threshold = self.effect_sliders[effect_key].get() if self.effect_sliders[effect_key] else 50
                threshold_value = int(255 * (threshold / 100.0))
                pixels = self.processed_pil_image.load()
                width, height = self.processed_pil_image.size
                
                for x in range(width):
                    for y in range(height):
                        r, g, b = pixels[x, y]
                        gray = int(0.299 * r + 0.587 * g + 0.114 * b)
                        value = 255 if gray > threshold_value else 0
                        pixels[x, y] = (value, value, value)
            
            elif effect_key == "normalize":
                from PIL import ImageOps
                self.processed_pil_image = ImageOps.autocontrast(self.processed_pil_image)
            
            elif effect_key == "equalize":
                # Simple histogram equalization
                from PIL import ImageOps
                self.processed_pil_image = ImageOps.equalize(self.processed_pil_image)
            
            elif effect_key == "resize_width":
                width_factor = self.effect_sliders[effect_key].get() if self.effect_sliders[effect_key] else 0
                if width_factor != 0:
                    current_width, current_height = self.processed_pil_image.size
                    # Calculate new width: +1 = 10% increase, -1 = 10% decrease
                    new_width = int(current_width * (1.0 + (width_factor * 0.1)))
                    # Keep aspect ratio by adjusting height proportionally
                    aspect_ratio = current_height / current_width
                    new_height = int(new_width * aspect_ratio)
                    
                    # Resize image
                    self.processed_pil_image = self.processed_pil_image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            elif effect_key == "resize_height":
                height_factor = self.effect_sliders[effect_key].get() if self.effect_sliders[effect_key] else 0
                if height_factor != 0:
                    current_width, current_height = self.processed_pil_image.size
                    # Calculate new height: +1 = 10% increase, -1 = 10% decrease
                    new_height = int(current_height * (1.0 + (height_factor * 0.1)))
                    # Keep aspect ratio by adjusting width proportionally
                    aspect_ratio = current_width / current_height
                    new_width = int(new_height * aspect_ratio)
                    
                    # Resize image
                    self.processed_pil_image = self.processed_pil_image.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            elif effect_key == "rotate":
                angle = self.effect_sliders[effect_key].get()
                if angle != 0:
                    # Rotate image using PIL
                    # expand=True makes the canvas larger to fit the rotated image
                    self.processed_pil_image = self.processed_pil_image.rotate(angle, expand=True)
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply {effect_key}: {str(e)}")
        finally:
            # Restore normal cursor and hide hourglass icon
            self.root.configure(cursor="")
            self.hourglass_label.pack_forget()
            self._set_status("Listo")
            self.root.update()  # Force update to show cursor change and hide icon
        
    def load_image(self):
        file_path = filedialog.askopenfilename(
            title="Select an image",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.gif *.tiff")]
        )
        
        if file_path:
            self._set_status(f"Cargando {os.path.basename(file_path)}...")
            self.current_image_path = file_path
            self.processed_image_path = None
            # Update window title with filename
            self.update_window_title(file_path)
            
            # Load and store original PIL image
            try:
                self.original_pil_image = Image.open(file_path)
                self.processed_pil_image = self.original_pil_image.copy()
                
                # Update viewport size based on image dimensions
                self.update_viewport_size(self.original_pil_image)
                
                # Calculate zoom to fit entire image in viewport
                fit_zoom = self.calculate_fit_to_viewport_zoom(self.original_pil_image)
                
                # Set initial zoom levels to fit entire image
                self.original_zoom_level = fit_zoom
                self.processed_zoom_level = fit_zoom
                
                # Reset viewport positions
                self.original_viewport_x = 0
                self.original_viewport_y = 0
                self.processed_viewport_x = 0
                self.processed_viewport_y = 0
                
                self.display_both_images()
                self.show_zoom_info()
                self._set_status(f"Listo — {os.path.basename(file_path)}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load image: {str(e)}")
                self._set_status("Error al cargar la imagen")
            
    def display_image(self, pil_image, is_processed=False):
        try:
            if pil_image is None:
                return
                
            # Get current zoom level and viewport position
            zoom_level = self.processed_zoom_level if is_processed else self.original_zoom_level
            viewport_x = self.processed_viewport_x if is_processed else self.original_viewport_x
            viewport_y = self.processed_viewport_y if is_processed else self.original_viewport_y
            
            # Calculate the full zoomed image dimensions
            zoomed_width = int(pil_image.width * zoom_level)
            zoomed_height = int(pil_image.height * zoom_level)
            
            # Resize the entire image with zoom
            if zoom_level != 1.0:
                zoomed_image = pil_image.resize((zoomed_width, zoomed_height), Image.Resampling.LANCZOS)
            else:
                zoomed_image = pil_image
            
            # Calculate crop boundaries for 420x420 viewport
            crop_left = viewport_x
            crop_top = viewport_y
            crop_right = min(viewport_x + self.viewport_size, zoomed_width)
            crop_bottom = min(viewport_y + self.viewport_size, zoomed_height)
            
            # Ensure we don't crop outside image boundaries
            if crop_left >= zoomed_width or crop_top >= zoomed_height:
                # Reset viewport if it's outside the image
                if is_processed:
                    self.processed_viewport_x = 0
                    self.processed_viewport_y = 0
                else:
                    self.original_viewport_x = 0
                    self.original_viewport_y = 0
                crop_left = 0
                crop_top = 0
                crop_right = min(self.viewport_size, zoomed_width)
                crop_bottom = min(self.viewport_size, zoomed_height)
            
            # Handle image display based on zoom level
            if zoomed_width <= self.viewport_size and zoomed_height <= self.viewport_size:
                # Image fits entirely within viewport, center it
                display_image = Image.new('RGB', (self.viewport_size, self.viewport_size), (0, 0, 0))
                
                # Calculate centered position
                paste_x = (self.viewport_size - zoomed_width) // 2
                paste_y = (self.viewport_size - zoomed_height) // 2
                
                display_image.paste(zoomed_image, (paste_x, paste_y))
                
            elif zoomed_width > self.viewport_size or zoomed_height > self.viewport_size:
                # Image is larger than viewport, crop it
                cropped_image = zoomed_image.crop((crop_left, crop_top, crop_right, crop_bottom))
                
                # If the cropped area is smaller than 420x420 (at edges), pad it
                if cropped_image.width < self.viewport_size or cropped_image.height < self.viewport_size:
                    # Create a black background
                    final_image = Image.new('RGB', (self.viewport_size, self.viewport_size), (0, 0, 0))
                    # Paste the cropped image in the top-left corner
                    final_image.paste(cropped_image, (0, 0))
                    display_image = final_image
                else:
                    display_image = cropped_image
            else:
                # Image fits exactly or needs slight adjustment
                display_image = zoomed_image.resize((self.viewport_size, self.viewport_size), Image.Resampling.LANCZOS)
            
            # Convert to CTkImage with fixed 420x420 size
            ctk_image = ctk.CTkImage(light_image=display_image, dark_image=display_image, size=(self.viewport_size, self.viewport_size))
            
            # Update appropriate label
            if is_processed:
                self.processed_label.configure(image=ctk_image, text="")
                self.processed_label.image = ctk_image  # Keep a reference
            else:
                self.original_label.configure(image=ctk_image, text="")
                self.original_label.image = ctk_image  # Keep a reference
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to display image: {str(e)}")
    def save_to_history(self):
        """Save current processed image to history for undo functionality"""
        if self.processed_pil_image:
            # Create a copy of the current processed image
            import copy
            self.effect_history.append(copy.deepcopy(self.processed_pil_image))
            if len(self.effect_history) > self.max_history:
                self.effect_history.pop(0)
    
    def undo_last_effect(self):
        """Undo the last applied effect"""
        if len(self.effect_history) > 0:
            # Restore the previous state
            self.processed_pil_image = self.effect_history.pop()
            self.display_both_images()
        else:
            messagebox.showinfo("Info", "No effects to undo")
    
    def reset_image(self):
        """Reset the processed image to original"""
        if self.original_pil_image:
            self.processed_pil_image = self.original_pil_image.copy()
            self.display_both_images()
            
            # Reset all effect sliders to default values
            for effect_key, effect_def in self.effects_definitions.items():
                if effect_key in self.effect_sliders and self.effect_sliders[effect_key]:
                    slider = self.effect_sliders[effect_key]
                    parameters = effect_def.get("parameters", {})
                    
                    if parameters:
                        # Get first parameter and its default value
                        param_name = list(parameters.keys())[0]
                        param_info = parameters[param_name]
                        
                        if isinstance(param_info, dict):
                            default_val = param_info.get("default", 0)
                        else:
                            default_val = param_info
                        
                        slider.set(default_val)
                        
                        # Update value label
                        if effect_key in self.effect_value_labels:
                            self.effect_value_labels[effect_key].configure(text=str(default_val))
                
    def display_both_images(self):
        """Display both original and processed images"""
        if self.original_pil_image:
            self.display_image(self.original_pil_image, is_processed=False)
        
        if self.processed_pil_image:
            self.display_image(self.processed_pil_image, is_processed=True)
        elif self.original_pil_image:
            # If no processed image, show original in both
            self.display_image(self.original_pil_image, is_processed=True)
        else:
            # No image loaded, show drag and drop area
            self.show_drop_area()
            
    def apply_blur(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            from PIL import ImageFilter
            blur_radius = self.blur_slider.get()
            
            # Apply blur effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            if blur_radius > 0:
                self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.GaussianBlur(radius=blur_radius))
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply blur: {str(e)}")
            
    def apply_brightness(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            from PIL import ImageEnhance
            brightness_value = self.brightness_slider.get()
            
            # Apply brightness effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            if brightness_value != 0:
                enhancer = ImageEnhance.Brightness(self.processed_pil_image)
                # Convert slider value (-100 to 100) to enhancement factor (0.0 to 2.0)
                factor = 1.0 + (brightness_value / 100.0)
                self.processed_pil_image = enhancer.enhance(factor)
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to adjust brightness: {str(e)}")
            
    def apply_contrast(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            from PIL import ImageEnhance
            contrast_value = self.contrast_slider.get()
            
            # Apply contrast effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            if contrast_value != 0:
                enhancer = ImageEnhance.Contrast(self.processed_pil_image)
                # Convert slider value (-100 to 100) to enhancement factor (0.0 to 2.0)
                factor = 1.0 + (contrast_value / 100.0)
                self.processed_pil_image = enhancer.enhance(factor)
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to adjust contrast: {str(e)}")
            
    def apply_saturation(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            from PIL import ImageEnhance
            saturation_value = self.saturation_slider.get()
            
            # Apply saturation effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            if saturation_value != 100:
                enhancer = ImageEnhance.Color(self.processed_pil_image)
                # Convert slider value (0 to 200) to enhancement factor (0.0 to 2.0)
                factor = saturation_value / 100.0
                self.processed_pil_image = enhancer.enhance(factor)
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to adjust saturation: {str(e)}")
            
    def apply_charcoal(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            charcoal_radius = self.charcoal_slider.get()
            
            # Apply charcoal effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            if charcoal_radius > 0:
                # Convert to grayscale first
                self.processed_pil_image = self.processed_pil_image.convert('L')
                # Apply edge detection and invert for charcoal effect
                from PIL import ImageFilter
                self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.FIND_EDGES)
                self.processed_pil_image = self.processed_pil_image.convert('RGB')
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply charcoal effect: {str(e)}")
            
    def apply_oil_paint(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            oil_radius = int(self.oil_slider.get())
            
            # Apply oil paint effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            if oil_radius > 1:
                from PIL import ImageFilter
                # Use median filter as oil paint approximation
                self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.MedianFilter(size=oil_radius))
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply oil paint effect: {str(e)}")
            
    def apply_sketch(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            # Apply sketch effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            # Convert to grayscale and apply edge detection
            self.processed_pil_image = self.processed_pil_image.convert('L')
            from PIL import ImageFilter
            self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.FIND_EDGES)
            self.processed_pil_image = self.processed_pil_image.convert('RGB')
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply sketch effect: {str(e)}")
            
    def apply_emboss(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            # Apply emboss effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            from PIL import ImageFilter
            self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.EMBOSS)
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply emboss effect: {str(e)}")
            
    def apply_edge(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            # Apply edge detection to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            self.processed_pil_image = self.processed_pil_image.convert('L')
            from PIL import ImageFilter
            self.processed_pil_image = self.processed_pil_image.filter(ImageFilter.FIND_EDGES)
            self.processed_pil_image = self.processed_pil_image.convert('RGB')
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply edge detection: {str(e)}")
            
    def apply_sepia(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            # Apply sepia tone to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            pixels = self.processed_pil_image.load()
            width, height = self.processed_pil_image.size
            
            for x in range(width):
                for y in range(height):
                    r, g, b = pixels[x, y]
                    # Sepia tone formula
                    tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                    tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                    tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                    pixels[x, y] = (min(255, tr), min(255, tg), min(255, tb))
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply sepia effect: {str(e)}")
            
    def apply_grayscale(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            # Convert to grayscale
            self.processed_pil_image = self.original_pil_image.copy()
            self.processed_pil_image = self.processed_pil_image.convert('L').convert('RGB')
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to convert to grayscale: {str(e)}")
            
    def apply_vintage(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            # Apply vintage effect (sepia + vignette)
            self.processed_pil_image = self.original_pil_image.copy()
            
            # Apply sepia
            pixels = self.processed_pil_image.load()
            width, height = self.processed_pil_image.size
            
            for x in range(width):
                for y in range(height):
                    r, g, b = pixels[x, y]
                    tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                    tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                    tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                    pixels[x, y] = (min(255, tr), min(255, tg), min(255, tb))
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply vintage effect: {str(e)}")
            
    def apply_polaroid(self):
        if not self.original_pil_image:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        try:
            # Save current state to history before applying new effect
            self.save_to_history()
            
            # Apply polaroid effect to PIL image
            self.processed_pil_image = self.original_pil_image.copy()
            
            # Add white border
            from PIL import ImageOps
            self.processed_pil_image = ImageOps.expand(self.processed_pil_image, border=20, fill='white')
            
            # Apply slight sepia
            pixels = self.processed_pil_image.load()
            width, height = self.processed_pil_image.size
            
            for x in range(width):
                for y in range(height):
                    r, g, b = pixels[x, y]
                    tr = int(0.393 * r + 0.769 * g + 0.189 * b)
                    tg = int(0.349 * r + 0.686 * g + 0.168 * b)
                    tb = int(0.272 * r + 0.534 * g + 0.131 * b)
                    pixels[x, y] = (min(255, tr), min(255, tg), min(255, tb))
            
            # Keep processed file path for saving
            if not self.processed_image_path:
                temp_dir = tempfile.mkdtemp()
                self.processed_image_path = os.path.join(temp_dir, "processed.jpg")
            
            # Save processed image
            self.processed_pil_image.save(self.processed_image_path)
            
            # Display result
            self.display_both_images()
                
        except Exception as e:
            messagebox.showerror("Error", f"Failed to apply polaroid effect: {str(e)}")
            
    def save_image(self):
        if not self.processed_image_path and not self.current_image_path:
            messagebox.showwarning("Warning", "No image to save")
            return
        
        # Get the original filename to use as default name
        original_filename = None
        if self.current_image_path:
            original_filename = os.path.basename(self.current_image_path)
        elif self.processed_image_path:
            original_filename = os.path.basename(self.processed_image_path)
        
        save_path = filedialog.asksaveasfilename(
            title="Save image",
            defaultextension=".jpg",
            initialfile=original_filename if original_filename else "",
            filetypes=[("JPEG files", "*.jpg"), ("PNG files", "*.png"), 
                      ("All files", "*.*")]
        )
        
        if save_path:
            # Check if file already exists
            if os.path.exists(save_path):
                response = messagebox.askyesno(
                    "File Exists",
                    f"The file '{os.path.basename(save_path)}' already exists.\n\nDo you want to replace it?",
                    icon=messagebox.WARNING
                )
                if not response:
                    return  # User chose not to replace
            
            try:
                self._set_status(f"Guardando {os.path.basename(save_path)}...")
                source_path = self.processed_image_path if self.processed_image_path else self.current_image_path
                shutil.copy2(source_path, save_path)
                self._set_status(f"Listo — guardado {os.path.basename(save_path)}")
                messagebox.showinfo("Success", "Image saved successfully!")
            except Exception as e:
                self._set_status("Error al guardar la imagen")
                messagebox.showerror("Error", f"Failed to save image: {str(e)}")
            
    def get_current_effects_values(self):
        """Get current values of all effect sliders"""
        effects_values = {}
        
        # Get effects values using dynamic slider system
        for effect_key, effect_def in self.effects_definitions.items():
            if effect_key in self.effect_sliders and self.effect_sliders[effect_key] is not None:
                parameters = effect_def.get("parameters", {})
                effect_values = {}
                
                for param_name in parameters.keys():
                    if effect_key == "blur":
                        # Special case for blur - needs both radius and sigma
                        effect_values = {
                            "radius": self.effect_sliders[effect_key].get(),
                            "sigma": self.effect_sliders[effect_key].get()
                        }
                        break
                    else:
                        # Get value from slider
                        value = self.effect_sliders[effect_key].get()
                        # Convert to int for integer parameters
                        param_range = effect_def.get("parameter_ranges", {})
                        if param_name in param_range and param_range[param_name].get("type") == "int":
                            value = int(value)
                        effect_values[param_name] = value
                
                effects_values[effect_key] = effect_values
                effects_values["sketch"] = {
            "radius": 0  # Default value for sketch
        }
        effects_values["emboss"] = {
            "radius": 0  # Default value for emboss
        }
        effects_values["edge"] = {
            "radius": 1  # Default value for edge
        }
        effects_values["sepia"] = {
            "threshold": 0.8  # Default value for sepia
        }
        effects_values["grayscale"] = {}
        effects_values["vintage"] = {
            "threshold": 0.6,
            "radius": 0.5,
            "sigma": 0.1
        }
        effects_values["polaroid"] = {
            "angle": 0  # Default value for polaroid
        }
        
        return effects_values
        
    def save_effects(self):
        """Save current effects configuration to JSON file"""
        if not self.current_image_path:
            messagebox.showwarning("Warning", "Please load an image first")
            return
            
        save_path = filedialog.asksaveasfilename(
            title="Save Effects Configuration",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if save_path:
            try:
                effects_data = {
                    "metadata": {
                        "app_name": "ImageMagick Effects Studio",
                        "version": "1.0",
                        "image_file": os.path.basename(self.current_image_path),
                        "created_at": None  # Will be filled by current time
                    },
                    "effects": {}
                }
                
                # Get current effects values
                current_values = self.get_current_effects_values()
                
                # Build effects data with commands and parameters
                for effect_key, effect_def in self.effects_definitions.items():
                    if effect_key in current_values:
                        effect_data = {
                            "name": effect_def["name"],
                            "command": effect_def["command"],
                            "parameters": current_values[effect_key],
                            "parameter_ranges": effect_def["parameters"],
                            "description": effect_def["description"]
                        }
                        effects_data["effects"][effect_key] = effect_data
                
                # Add timestamp
                import datetime
                effects_data["metadata"]["created_at"] = datetime.datetime.now().isoformat()
                
                # Save to JSON file
                with open(save_path, 'w', encoding='utf-8') as f:
                    json.dump(effects_data, f, indent=2, ensure_ascii=False)
                
                messagebox.showinfo("Success", f"Effects configuration saved to {os.path.basename(save_path)}")
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save effects: {str(e)}")
                
    def export_effects(self):
        """Export current effects_definitions to JSON file"""
        file_path = filedialog.asksaveasfilename(
            title="Export Effects Configuration",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if file_path:
            try:
                # Build export data structure
                export_data = {
                    "metadata": {
                        "app_name": "ImageMagick Effects Studio",
                        "version": "1.0",
                        "description": "Exported effects configuration",
                        "exported_at": None
                    },
                    "effects": {}
                }
                
                # Add current effects to export data
                for effect_key, effect_def in self.effects_definitions.items():
                    effect_data = {
                        "name": effect_def.get("name", effect_key),
                        "command": effect_def.get("command", ""),
                        "parameters": {},
                        "parameter_ranges": effect_def.get("parameters", {}),
                        "description": effect_def.get("description", "")
                    }
                    
                    # Set current parameter values
                    for param_name, param_info in effect_def.get("parameters", {}).items():
                        if isinstance(param_info, dict) and "default" in param_info:
                            effect_data["parameters"][param_name] = param_info["default"]
                        else:
                            effect_data["parameters"][param_name] = param_info
                    
                    export_data["effects"][effect_key] = effect_data
                
                # Add timestamp
                import datetime
                export_data["metadata"]["exported_at"] = datetime.datetime.now().isoformat()
                
                # Save to file
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(export_data, f, indent=2, ensure_ascii=False)
                
                messagebox.showinfo("Success", f"Effects exported to {os.path.basename(file_path)}")
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to export effects: {str(e)}")
                
    def load_effects(self):
        """Load effects configuration from JSON file"""
        load_path = filedialog.askopenfilename(
            title="Load Effects Configuration",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        
        if load_path:
            try:
                with open(load_path, 'r', encoding='utf-8') as f:
                    effects_data = json.load(f)
                
                # Apply loaded effects to sliders
                if "effects" in effects_data:
                    for effect_key, effect_data in effects_data["effects"].items():
                        if effect_key in self.effects_definitions:
                            # Update sliders based on loaded parameters
                            if effect_key == "blur" and "radius" in effect_data["parameters"]:
                                self.blur_slider.set(effect_data["parameters"]["radius"])
                            elif effect_key == "brightness" and "brightness" in effect_data["parameters"]:
                                self.brightness_slider.set(effect_data["parameters"]["brightness"])
                            elif effect_key == "contrast" and "contrast" in effect_data["parameters"]:
                                self.contrast_slider.set(effect_data["parameters"]["contrast"])
                            elif effect_key == "saturation" and "saturation" in effect_data["parameters"]:
                                self.saturation_slider.set(effect_data["parameters"]["saturation"])
                            elif effect_key == "charcoal" and "radius" in effect_data["parameters"]:
                                self.charcoal_slider.set(effect_data["parameters"]["radius"])
                            elif effect_key == "oil_paint" and "radius" in effect_data["parameters"]:
                                self.oil_slider.set(effect_data["parameters"]["radius"])
                
                # Show info about loaded configuration
                metadata = effects_data.get("metadata", {})
                info_msg = f"Loaded effects configuration:\n"
                if "image_file" in metadata:
                    info_msg += f"Original image: {metadata['image_file']}\n"
                if "created_at" in metadata:
                    info_msg += f"Created: {metadata['created_at']}\n"
                info_msg += f"Effects: {len(effects_data.get('effects', {}))} loaded"
                
                messagebox.showinfo("Effects Loaded", info_msg)
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load effects: {str(e)}")
                
    def setup_drag_drop(self):
        """Setup drag and drop using tkinterdnd2 with CustomTkinter"""
        try:
            # Enable drag and drop for the main window
            self.root.drop_target_register(DND_ALL)
            self.root.dnd_bind('<<Drop>>', self.handle_drop)
            
            # Enable drag and drop for the left panel (original image area)
            if hasattr(self, 'left_frame'):
                self.left_frame.drop_target_register(DND_FILES)
                self.left_frame.dnd_bind('<<Drop>>', self.handle_drop)
                self.left_frame.dnd_bind('<<DragEnter>>', self.on_drag_enter)
                self.left_frame.dnd_bind('<<DragLeave>>', self.on_drag_leave)
            
            # Enable drag and drop for the right panel (processed image area)
            if hasattr(self, 'right_frame'):
                self.right_frame.drop_target_register(DND_FILES)
                self.right_frame.dnd_bind('<<Drop>>', self.handle_drop)
                self.right_frame.dnd_bind('<<DragEnter>>', self.on_drag_enter)
                self.right_frame.dnd_bind('<<DragLeave>>', self.on_drag_leave)
            
            print("Real drag and drop enabled with CustomTkinter + tkinterdnd2!")
            
        except Exception as e:
            print(f"Failed to setup drag and drop: {str(e)}")
            print("You can still load images using the 'Load' button")
    
    def handle_drop(self, event):
        """Handle dropped files using tkinterdnd2"""
        try:
            print(f"Drop event received: {event.data}")
            
            # Get the file paths from the drop event
            files = self.root.tk.splitlist(event.data)
            
            if not files:
                print("No files in drop event")
                return
            
            # Take the first file
            file_path = files[0]
            
            # Remove curly braces that sometimes appear in Windows paths
            file_path = file_path.strip('{}')
            
            print(f"File dropped: {file_path}")
            
            # Check if it's an image file
            image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
            if not file_path.lower().endswith(image_extensions):
                print(f"Not an image file: {file_path}")
                return
            
            # Check if file exists
            if not os.path.exists(file_path):
                print(f"File not found: {file_path}")
                return
            
            # Load the image
            self.load_image_from_path(file_path)
            
        except Exception as e:
            print(f"Error handling dropped file: {str(e)}")
    
    def on_drag_enter(self, event):
        """Handle drag enter event - visual feedback"""
        try:
            if hasattr(self, 'left_frame'):
                self.left_frame.configure(border_color="blue")
            if hasattr(self, 'right_frame'):
                self.right_frame.configure(border_color="blue")
        except:
            pass
    
    def on_drag_leave(self, event):
        """Handle drag leave event - reset visual feedback"""
        try:
            if hasattr(self, 'left_frame'):
                self.left_frame.configure(border_color="gray40")
            if hasattr(self, 'right_frame'):
                self.right_frame.configure(border_color="gray40")
        except:
            pass
    
    def monitor_file_changes(self):
        """Monitor for file changes and clipboard"""
        try:
            import time
            from pathlib import Path
            
            current_time = time.time()
            
            # Check clipboard for file paths
            try:
                clipboard_data = self.root.clipboard_get()
                if clipboard_data and '\\' in clipboard_data and '.' in clipboard_data:
                    if os.path.exists(clipboard_data):
                        image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
                        if clipboard_data.lower().endswith(image_extensions):
                            if clipboard_data not in self.recent_files:
                                print(f"Found image file in clipboard: {clipboard_data}")
                                self.recent_files.add(clipboard_data)
                                self.load_image_from_path(clipboard_data)
                                return
            except:
                pass
            
            # Check common directories for recently modified image files
            if current_time - self.last_checked_time > 2:  # Check every 2 seconds
                self.last_checked_time = current_time
                
                common_dirs = [
                    Path.home() / "Desktop",
                    Path.home() / "Downloads", 
                    Path.home() / "Pictures",
                    Path.home() / "Documents"
                ]
                
                image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
                
                for directory in common_dirs:
                    if directory.exists():
                        try:
                            for file_path in directory.iterdir():
                                if (file_path.is_file() and 
                                    file_path.suffix.lower() in image_extensions and
                                    current_time - file_path.stat().st_mtime < 3):  # Modified in last 3 seconds
                                    
                                    file_str = str(file_path)
                                    if file_str not in self.recent_files:
                                        print(f"Found recently modified image: {file_str}")
                                        self.recent_files.add(file_str)
                                        self.load_image_from_path(file_str)
                                        return
                        except:
                            continue
            
            # Clean up old files from recent_files (older than 10 seconds)
            self.recent_files = {f for f in self.recent_files if os.path.exists(f) and current_time - os.path.getmtime(f) < 10}
            
            # Schedule next check
            self.root.after(200, self.monitor_file_changes)
            
        except Exception as e:
            print(f"Error in file monitoring: {str(e)}")
            # Schedule next check anyway
            self.root.after(500, self.monitor_file_changes)
    
    def setup_window_subclass(self, hwnd):
        """Subclass the window to intercept WM_DROPFILES messages"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Define the window procedure type
            WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
            
            # Store the original window procedure
            self.original_wnd_proc = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_WNDPROC)
            
            # Create our custom window procedure
            self.custom_wnd_proc = WNDPROC(self.window_proc_for_drop)
            
            # Set our custom window procedure
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_WNDPROC, self.custom_wnd_proc)
            
            print("Window subclassed for WM_DROPFILES")
            
        except Exception as e:
            print(f"Failed to subclass window: {str(e)}")
            # Fallback to periodic checking
            self.root.after(100, self.check_for_dropped_files_periodic)
    
    def window_proc_for_drop(self, hwnd, msg, wParam, lParam):
        """Custom window procedure to handle WM_DROPFILES"""
        try:
            import ctypes
            from ctypes import wintypes
            
            WM_DROPFILES = 0x0233
            
            if msg == WM_DROPFILES:
                print("WM_DROPFILES intercepted!")
                self.handle_drop_files_real(wParam)
                return 0  # We handled this message
            
            # Call the original window procedure for other messages
            return ctypes.windll.user32.CallWindowProcW(self.original_wnd_proc, hwnd, msg, wParam, lParam)
            
        except Exception as e:
            print(f"Error in custom window proc: {str(e)}")
            # Call original procedure as fallback
            try:
                return ctypes.windll.user32.CallWindowProcW(self.original_wnd_proc, hwnd, msg, wParam, lParam)
            except:
                return 0
    
    def check_for_dropped_files_periodic(self):
        """Periodically check for dropped files using Windows message queue"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Check for WM_DROPFILES messages in the queue
            class MSG(ctypes.Structure):
                _fields_ = [
                    ("hwnd", wintypes.HWND),
                    ("message", wintypes.UINT),
                    ("wParam", wintypes.WPARAM),
                    ("lParam", wintypes.LPARAM),
                    ("time", wintypes.DWORD),
                    ("pt", wintypes.POINT)
                ]
            
            WM_DROPFILES = 0x0233
            
            msg = MSG()
            # Check if there's a WM_DROPFILES message
            while ctypes.windll.user32.PeekMessageW(ctypes.byref(msg), None, WM_DROPFILES, WM_DROPFILES, 1):
                print("Found WM_DROPFILES message!")
                # Handle the dropped files
                self.handle_drop_files_real(msg.wParam)
                # Remove the message from queue
                ctypes.windll.user32.PeekMessageW(ctypes.byref(msg), None, WM_DROPFILES, WM_DROPFILES, 1)
            
            # Also check clipboard as fallback
            try:
                clipboard_data = self.root.clipboard_get()
                if clipboard_data and '\\' in clipboard_data and '.' in clipboard_data:
                    if os.path.exists(clipboard_data):
                        image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
                        if clipboard_data.lower().endswith(image_extensions):
                            print(f"Found image file in clipboard: {clipboard_data}")
                            self.load_image_from_path(clipboard_data)
                            return
            except:
                pass
            
            # Schedule next check
            self.root.after(100, self.check_for_dropped_files_periodic)
            
        except Exception as e:
            print(f"Error in periodic check: {str(e)}")
            # Schedule next check anyway
            self.root.after(100, self.check_for_dropped_files_periodic)
    
    def handle_drop_files_real(self, hDrop):
        """Handle dropped files using Windows API"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Get the number of files
            file_count = ctypes.windll.shell32.DragQueryFileW(hDrop, 0xFFFFFFFF, None, 0)
            
            print(f"Number of files dropped: {file_count}")
            
            if file_count > 0:
                # Get the first file path
                buffer = ctypes.create_unicode_buffer(260)
                ctypes.windll.shell32.DragQueryFileW(hDrop, 0, buffer, 260)
                file_path = buffer.value
                
                print(f"File dropped: {file_path}")
                
                # Check if it's an image file
                image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
                if not file_path.lower().endswith(image_extensions):
                    print(f"Not an image file: {file_path}")
                    return
                
                # Check if file exists
                if not os.path.exists(file_path):
                    print(f"File not found: {file_path}")
                    return
                
                # Load the image
                self.load_image_from_path(file_path)
                
                # Clean up
                ctypes.windll.shell32.DragFinish(hDrop)
                
        except Exception as e:
            print(f"Error handling dropped files: {str(e)}")
    
    def setup_ctypes_drag_drop(self):
        """Setup drag and drop using ctypes as fallback"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Windows constants
            WS_EX_ACCEPTFILES = 0x00000010
            GWL_EXSTYLE = -20
            
            # Get the window handle for the main window
            hwnd = self.root.winfo_id()
            
            if hwnd:
                # Get current window style
                current_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                
                # Set the window to accept files
                new_style = current_style | WS_EX_ACCEPTFILES
                ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
                
                print("Windows drag and drop enabled with ctypes")
                
                # Try to subclass the window to handle WM_DROPFILES
                self.subclass_window(hwnd)
                
                return True
            else:
                print("Could not get window handle for drag and drop")
                
        except Exception as e:
            print(f"ctypes drag and drop setup failed: {str(e)}")
        
        return False
    
    def subclass_window(self, hwnd):
        """Subclass the window to handle WM_DROPFILES messages"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Define the window procedure type
            WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
            
            # Store the original window procedure
            self.original_wnd_proc = ctypes.windll.user32.GetWindowLongW(hwnd, -4)  # GWL_WNDPROC = -4
            
            # Create our window procedure
            self.custom_wnd_proc = WNDPROC(self.custom_window_proc)
            
            # Set our custom window procedure
            ctypes.windll.user32.SetWindowLongW(hwnd, -4, ctypes.cast(self.custom_wnd_proc, ctypes.c_void_p))
            
            print("Window subclassed for drag and drop")
            
        except Exception as e:
            print(f"Failed to subclass window: {str(e)}")
    
    def custom_window_proc(self, hwnd, msg, wParam, lParam):
        """Custom window procedure to handle WM_DROPFILES"""
        try:
            import ctypes
            from ctypes import wintypes
            
            WM_DROPFILES = 0x0233
            
            if msg == WM_DROPFILES:
                print("WM_DROPFILES received in custom window proc!")
                self.handle_drop_files(wParam)
                return 0
            
            # Call the original window procedure for other messages
            return ctypes.windll.user32.CallWindowProcW(self.original_wnd_proc, hwnd, msg, wParam, lParam)
            
        except Exception as e:
            print(f"Error in custom window proc: {str(e)}")
            return 0
    
    def drop_files_proc(self, hwnd, msg, wParam, lParam):
        """Window procedure for handling drop files"""
        try:
            import win32gui
            import win32con
            
            if msg == win32con.WM_DROPFILES:
                print("WM_DROPFILES received!")
                self.handle_drop_files(wParam)
                return 0
            
            # Call the original window procedure
            return win32gui.CallWindowProc(self.old_win_proc, hwnd, msg, wParam, lParam)
            
        except Exception as e:
            print(f"Error in drop files proc: {str(e)}")
            return 0
    
    def handle_drop_files(self, hDrop):
        """Handle dropped files"""
        try:
            import win32gui
            
            # Get the number of files
            file_count = win32gui.DragQueryFile(hDrop, -1, None, 0)
            
            print(f"Number of files dropped: {file_count}")
            
            if file_count > 0:
                # Get the first file path
                buffer_len = win32gui.DragQueryFile(hDrop, 0, None, 0) + 1
                file_path = win32gui.DragQueryFile(hDrop, 0, buffer_len)
                
                print(f"File dropped: {file_path}")
                
                # Clean up
                win32gui.DragFinish(hDrop)
                
                # Load the image
                self.load_image_from_path(file_path)
                
        except Exception as e:
            print(f"Error handling dropped files: {str(e)}")
            # Fallback to ctypes method
            self.handle_drop_files_ctypes(hDrop)
    
    def handle_drop_files_ctypes(self, hDrop):
        """Handle dropped files using ctypes"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Get the number of files
            file_count = ctypes.windll.shell32.DragQueryFileW(hDrop, 0xFFFFFFFF, None, 0)
            
            print(f"Number of files dropped: {file_count}")
            
            if file_count > 0:
                # Get the first file path
                buffer = ctypes.create_unicode_buffer(260)
                ctypes.windll.shell32.DragQueryFileW(hDrop, 0, buffer, 260)
                file_path = buffer.value
                
                print(f"File dropped: {file_path}")
                
                # Clean up
                ctypes.windll.shell32.DragFinish(hDrop)
                
                # Load the image
                self.load_image_from_path(file_path)
                
        except Exception as e:
            print(f"Error handling dropped files with ctypes: {str(e)}")
    
    def on_mouse_click(self, event):
        """Handle mouse click - start potential drag"""
        self.drag_active = True
        self.drag_start_x = event.x
        self.drag_start_y = event.y
    
    def on_mouse_drag(self, event):
        """Handle mouse drag - show visual feedback"""
        if self.drag_active:
            # Check if this might be a file drag (significant movement)
            if abs(event.x - self.drag_start_x) > 20 or abs(event.y - self.drag_start_y) > 20:
                # Show drop area if not already visible
                if not self.original_pil_image:
                    self.show_drop_area()
    
    def on_mouse_release(self, event):
        """Handle mouse release - check for dropped files"""
        self.drag_active = False
        
        # Check if files were dropped by checking recent files or clipboard
        self.check_recent_files()
    
    def check_recent_files(self):
        """Check for recently accessed files that might be dropped"""
        try:
            # This is a simple approach - check if there are any recently modified image files
            # in common directories like Desktop, Downloads, etc.
            import time
            from pathlib import Path
            
            current_time = time.time()
            recent_threshold = 5  # Check files modified in last 5 seconds
            
            common_dirs = [
                Path.home() / "Desktop",
                Path.home() / "Downloads", 
                Path.home() / "Pictures"
            ]
            
            image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
            
            for directory in common_dirs:
                if directory.exists():
                    try:
                        for file_path in directory.iterdir():
                            if (file_path.is_file() and 
                                file_path.suffix.lower() in image_extensions and
                                current_time - file_path.stat().st_mtime < recent_threshold):
                                
                                print(f"Found recently modified image: {file_path}")
                                self.load_image_from_path(str(file_path))
                                return
                    except:
                        continue
                        
        except Exception as e:
            print(f"Error checking recent files: {str(e)}")
    
    def enable_drag_drop_for_widget(self, widget):
        """Enable drag and drop for a specific widget"""
        try:
            # Try to use tkinterdnd2 if available
            import tkinterdnd2 as tkdnd
            widget.drop_target_register(tkdnd.DND_FILES)
            widget.dnd_bind('<<Drop>>', self.handle_drop)
            widget.dnd_bind('<<DragEnter>>', self.on_drag_enter)
            widget.dnd_bind('<<DragLeave>>', self.on_drag_leave)
            print("tkinterdnd2 drag and drop enabled")
            return True
        except:
            # Fallback: try to enable using Windows API with message handling
            try:
                if os.name == 'nt':  # Windows
                    import ctypes
                    from ctypes import wintypes
                    
                    # Windows constants
                    WS_EX_ACCEPTFILES = 0x00000010
                    GWL_EXSTYLE = -20
                    WM_DROPFILES = 0x0233
                    
                    # Get the window handle
                    hwnd = widget.winfo_id()
                    
                    if hwnd:
                        # Get current window style
                        current_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                        
                        # Set the window to accept files
                        new_style = current_style | WS_EX_ACCEPTFILES
                        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, new_style)
                        
                        # Store the window handle for later use
                        self.drop_hwnd = hwnd
                        
                        # Set up a message hook to capture WM_DROPFILES
                        self.setup_windows_message_hook()
                        
                        print("Windows drag and drop enabled for widget")
                        return True
                    else:
                        print("Could not get widget handle for drag and drop")
            except Exception as e:
                print(f"Windows drag and drop failed: {str(e)}")
        
        return False
    
    def setup_windows_message_hook(self):
        """Set up a Windows message hook to capture WM_DROPFILES"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Define the hook procedure type
            HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_int))
            
            # Windows constants
            WH_GETMESSAGE = 3
            WM_DROPFILES = 0x0233
            
            # Store reference to prevent garbage collection
            self.hook_proc = HOOKPROC(self.windows_message_hook_proc)
            
            # Set the hook - use user32.GetModuleHandleW(None) for current module
            hMod = ctypes.windll.kernel32.GetModuleHandleW(None)
            threadId = ctypes.windll.kernel32.GetCurrentThreadId()
            
            self.hook_handle = ctypes.windll.user32.SetWindowsHookExW(
                WH_GETMESSAGE, self.hook_proc, hMod, threadId
            )
            
            if self.hook_handle:
                print("Windows message hook installed")
                # Start a message loop to process the hook
                self.root.after(100, self.check_windows_messages)
            else:
                print("Failed to install Windows message hook")
                # Try alternative approach
                self.try_alternative_drag_drop()
                
        except Exception as e:
            print(f"Failed to setup Windows message hook: {str(e)}")
            self.try_alternative_drag_drop()
    
    def try_alternative_drag_drop(self):
        """Try an alternative approach for drag and drop"""
        try:
            print("Trying alternative drag and drop approach...")
            # Use a simpler approach - just enable the window and check clipboard periodically
            self.root.after(200, self.check_for_dropped_files)
        except Exception as e:
            print(f"Alternative approach failed: {str(e)}")
    
    def windows_message_hook_proc(self, nCode, wParam, lParam):
        """Windows message hook procedure"""
        try:
            import ctypes
            from ctypes import wintypes
            
            WM_DROPFILES = 0x0233
            
            if nCode >= 0:
                # Get the message structure
                class MSG(ctypes.Structure):
                    _fields_ = [
                        ("hwnd", wintypes.HWND),
                        ("message", wintypes.UINT),
                        ("wParam", wintypes.WPARAM),
                        ("lParam", wintypes.LPARAM),
                        ("time", wintypes.DWORD),
                        ("pt", wintypes.POINT)
                    ]
                
                msg = ctypes.cast(lParam, ctypes.POINTER(MSG)).contents
                
                # Check if it's a WM_DROPFILES message
                if msg.message == WM_DROPFILES:
                    print("WM_DROPFILES message received!")
                    # Handle the drop
                    self.handle_windows_drop_message(msg.wParam)
                    return 1  # Prevent further processing
            
            # Call the next hook
            if hasattr(self, 'hook_handle') and self.hook_handle:
                return ctypes.windll.user32.CallNextHookExW(self.hook_handle, nCode, wParam, lParam)
            else:
                return 0
            
        except Exception as e:
            print(f"Error in message hook: {str(e)}")
            return 0
    
    def handle_windows_drop_message(self, hDrop):
        """Handle WM_DROPFILES message"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Get the number of files
            file_count = ctypes.windll.shell32.DragQueryFileW(hDrop, 0xFFFFFFFF, None, 0)
            
            print(f"Number of files dropped: {file_count}")
            
            if file_count > 0:
                # Get the first file path
                buffer = ctypes.create_unicode_buffer(260)
                ctypes.windll.shell32.DragQueryFileW(hDrop, 0, buffer, 260)
                file_path = buffer.value
                
                print(f"File dropped: {file_path}")
                
                # Clean up
                ctypes.windll.shell32.DragFinish(hDrop)
                
                # Load the image
                self.load_image_from_path(file_path)
                
        except Exception as e:
            print(f"Error handling Windows drop message: {str(e)}")
    
    def check_windows_messages(self):
        """Check for Windows messages periodically"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Process any pending messages
            class MSG(ctypes.Structure):
                _fields_ = [
                    ("hwnd", wintypes.HWND),
                    ("message", wintypes.UINT),
                    ("wParam", wintypes.WPARAM),
                    ("lParam", wintypes.LPARAM),
                    ("time", wintypes.DWORD),
                    ("pt", wintypes.POINT)
                ]
            
            msg = MSG()
            while ctypes.windll.user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                ctypes.windll.user32.TranslateMessage(ctypes.byref(msg))
                ctypes.windll.user32.DispatchMessageW(ctypes.byref(msg))
            
            # Schedule the next check
            self.root.after(50, self.check_windows_messages)
            
        except Exception as e:
            print(f"Error checking Windows messages: {str(e)}")
    
    def check_for_dropped_files(self):
        """Check for dropped files using alternative method"""
        try:
            # This is a fallback method - check if files were dropped by checking
            # if there are any recent file operations or clipboard changes
            import tkinter as tk
            
            # Check if clipboard contains file paths
            try:
                clipboard_data = self.root.clipboard_get()
                if clipboard_data and '\\' in clipboard_data and '.' in clipboard_data:
                    # Might be a file path
                    if os.path.exists(clipboard_data):
                        image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
                        if clipboard_data.lower().endswith(image_extensions):
                            print(f"Found image file in clipboard: {clipboard_data}")
                            self.load_image_from_path(clipboard_data)
            except:
                pass
            
            # Schedule the next check
            self.root.after(500, self.check_for_dropped_files)
            
        except Exception as e:
            print(f"Error in alternative drag drop check: {str(e)}")
    
    def cleanup_windows_hook(self):
        """Clean up the Windows message hook"""
        try:
            if hasattr(self, 'hook_handle') and self.hook_handle:
                ctypes.windll.user32.UnhookWindowsHookExW(self.hook_handle)
                print("Windows message hook cleaned up")
        except:
            pass
    
    def on_drag_enter(self, event):
        """Handle drag enter event"""
        try:
            self.drop_area.configure(border_color="blue")
            self.drop_label.configure(text="Drop image here!")
        except:
            pass
    
    def on_drag_leave(self, event):
        """Handle drag leave event"""
        try:
            self.drop_area.configure(border_color="gray40")
            self.drop_label.configure(text="Drag & Drop Images Here\nor use the Load button")
        except:
            pass
    
    def show_drop_area(self):
        """Show the drag and drop area"""
        try:
            if not self.original_pil_image:
                self.drop_area.place(relx=0.5, rely=0.5, anchor="center")
        except:
            pass
    
    def hide_drop_area(self):
        """Hide the drag and drop area"""
        try:
            self.drop_area.place_forget()
        except:
            pass
    
    def handle_windows_drop(self, event):
        """Handle files dropped onto the window using Windows API"""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Windows constants
            WM_DROPFILES = 0x0233
            
            # Get the drop handle from the event
            h_drop = event.data if hasattr(event, 'data') else None
            
            if h_drop is None:
                # Try alternative method - get from clipboard or recent files
                # For simplicity, we'll show a message to use the Load button
                print("Drag and drop detected, but file path extraction failed")
                print("Please use the 'Load' button to select your image file")
                return
            
            # Get the number of files
            file_count = ctypes.windll.shell32.DragQueryFileW(h_drop, 0xFFFFFFFF, None, 0)
            
            if file_count > 0:
                # Get the first file path
                buffer = ctypes.create_unicode_buffer(260)
                ctypes.windll.shell32.DragQueryFileW(h_drop, 0, buffer, 260)
                file_path = buffer.value
                
                # Clean up
                ctypes.windll.shell32.DragFinish(h_drop)
                
                # Check if it's an image file
                image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
                if not file_path.lower().endswith(image_extensions):
                    messagebox.showwarning("Invalid File", "Please drop an image file (JPG, PNG, BMP, GIF, TIFF, or WebP)")
                    return
                
                # Check if file exists
                if not os.path.exists(file_path):
                    messagebox.showerror("Error", f"File not found: {file_path}")
                    return
                
                # Load the image
                self.load_image_from_path(file_path)
                
        except Exception as e:
            print(f"Error handling Windows drop: {str(e)}")
            print("Please use the 'Load' button to select your image file")
    
    def handle_drop(self, event):
        """Handle files dropped onto the window (fallback method)"""
        try:
            # Try to get file path from event data
            if hasattr(event, 'data') and event.data:
                file_path = str(event.data)
                
                # Remove curly braces that sometimes appear in Windows paths
                file_path = file_path.strip('{}')
                
                # Check if it's an image file
                image_extensions = ('.jpg', '.jpeg', '.png', '.bmp', '.gif', '.tiff', '.webp')
                if not file_path.lower().endswith(image_extensions):
                    messagebox.showwarning("Invalid File", "Please drop an image file (JPG, PNG, BMP, GIF, TIFF, or WebP)")
                    return
                
                # Check if file exists
                if not os.path.exists(file_path):
                    messagebox.showerror("Error", f"File not found: {file_path}")
                    return
                
                # Load the image
                self.load_image_from_path(file_path)
            else:
                print("Drop event received but no file data found")
                
        except Exception as e:
            print(f"Error in handle_drop: {str(e)}")
            print("Please use the 'Load' button to select your image file")
    
    def load_image_from_path(self, file_path):
        """Load image from a given file path"""
        try:
            self._set_status(f"Cargando {os.path.basename(file_path)}...")
            self.current_image_path = file_path
            self.processed_image_path = None
            # Update window title with filename
            self.update_window_title(file_path)
            
            # Load and store original PIL image
            self.original_pil_image = Image.open(file_path)
            self.processed_pil_image = self.original_pil_image.copy()
            
            # Update viewport size based on image dimensions
            self.update_viewport_size(self.original_pil_image)
            
            # Calculate zoom to fit entire image in viewport
            fit_zoom = self.calculate_fit_to_viewport_zoom(self.original_pil_image)
            
            # Set initial zoom levels to fit entire image
            self.original_zoom_level = fit_zoom
            self.processed_zoom_level = fit_zoom
            
            # Reset viewport positions
            self.original_viewport_x = 0
            self.original_viewport_y = 0
            self.processed_viewport_x = 0
            self.processed_viewport_y = 0
            
            # Reset effect history
            self.effect_history.clear()
            
            # Reset all effect sliders to default values
            self.reset_image()
            
            # Hide the drop area since we now have an image
            self.hide_drop_area()
            
            self.display_both_images()
            self.show_zoom_info()
            
            print(f"Successfully loaded image: {os.path.basename(file_path)}")
            logging.info("Imagen cargada: %s", file_path)
            self._set_status(f"Listo — {os.path.basename(file_path)}")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load image: {str(e)}")
            logging.error("Error cargando imagen %s: %s", file_path, e)
            self._set_status("Error al cargar la imagen")
    
    def run(self):
        try:
            self.root.mainloop()
        finally:
            # Clean up Windows hook when application closes
            self.cleanup_windows_hook()

if __name__ == "__main__":
    logging.info("Arranque de la aplicacion")
    try:
        app = ImageMagickApp()
        app.run()
    except Exception as e:
        logging.error("Error fatal: %s", e, exc_info=True)
        raise
