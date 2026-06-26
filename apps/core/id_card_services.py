# apps/core/id_card_services.py

import os
import qrcode
import random
import re
import uuid
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
from datetime import timedelta
from django.utils import timezone
from django.core.files.base import ContentFile
from django.conf import settings


class IDCardService:
    """Service for generating high-resolution trader ID cards with clean layouts and header branding"""
    
    @staticmethod
    def generate_id_card(trader_id):
        """Generate complete ID card with front/back images for trader"""
        from .models import TraderProfile, IDCard
        
        trader = TraderProfile.objects.select_related('user').get(id=trader_id)
        
        # Check if ID card already exists
        existing_card = IDCard.objects.filter(trader=trader).first()
        if existing_card:
            return existing_card
        
        # Generate card number
        numbers = re.findall(r'\d+', trader.trader_id_code)
        trader_number = numbers[0] if numbers else str(trader.id)
        random_suffix = random.randint(100, 999)
        card_number = f"ID-{trader_number}-{random_suffix}"
        
        if len(card_number) > 50:
            card_number = f"ID-{trader_number}"[:50]
        
        # Generate QR code (only trader_id for scanning)
        qr_image = IDCardService._generate_qr_code(trader)
        
        # Save QR code
        qr_buffer = BytesIO()
        qr_image.save(qr_buffer, format='PNG')
        qr_buffer.seek(0)
        qr_filename = f"id_card_qr_{trader.trader_id_code}_{uuid.uuid4().hex[:8]}.png"
        
        # Generate front and back images
        front_image = IDCardService._generate_front_image(trader, qr_image)
        back_image = IDCardService._generate_back_image(trader, card_number)
        
        # Save front image
        front_buffer = BytesIO()
        front_image.save(front_buffer, format='PNG')
        front_buffer.seek(0)
        front_filename = f"id_card_front_{trader.trader_id_code}_{uuid.uuid4().hex[:8]}.png"
        
        # Save back image
        back_buffer = BytesIO()
        back_image.save(back_buffer, format='PNG')
        back_buffer.seek(0)
        back_filename = f"id_card_back_{trader.trader_id_code}_{uuid.uuid4().hex[:8]}.png"
        
        # Create ID card record
        id_card = IDCard.objects.create(
            trader=trader,
            card_number=card_number,
            expiry_date=timezone.now().date() + timedelta(days=365),
            status='active'
        )
        
        # Save all images
        id_card.qr_code.save(qr_filename, ContentFile(qr_buffer.getvalue()))
        id_card.front_image.save(front_filename, ContentFile(front_buffer.getvalue()))
        id_card.back_image.save(back_filename, ContentFile(back_buffer.getvalue()))
        id_card.save()
        
        return id_card
    
    @staticmethod
    def _generate_qr_code(trader):
        """Generate QR code with minimal trader data for scanning"""
        qr_data = trader.trader_id_code
        
        qr = qrcode.QRCode(
            version=2,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=12,
            border=1,
        )
        qr.add_data(qr_data)
        qr.make(fit=True)
        
        return qr.make_image(fill_color="#1A5F7A", back_color="white")
    
    @staticmethod
    def _get_font(size, bold=False):
        """Get font for card text with system safety fallbacks"""
        font_name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        font_paths = [
            f"/usr/share/fonts/truetype/dejavu/{font_name}",
            f"/System/Library/Fonts/Supplemental/Arial.ttf",
            f"C:\\Windows\\Fonts\\arial.ttf",
            f"C:\\Windows\\Fonts\\arialbd.ttf",
            f"C:\\Windows\\Fonts\\segoeui.ttf",
            f"C:\\Windows\\Fonts\\segoeuib.ttf",
        ]
        
        for path in font_paths:
            if os.path.exists(path):
                try:
                    return ImageFont.truetype(path, size)
                except:
                    continue
        return ImageFont.load_default()
    
    @staticmethod
    def _get_logo_image():
        """Helper to safely search and load the dms_logo.png file"""
        logo_paths = [
            os.path.join(settings.BASE_DIR, 'static', 'images', 'dms_logo.png'),
            os.path.join(settings.BASE_DIR, 'media', 'dms_logo.png'),
        ]
        for path in logo_paths:
            if os.path.exists(path):
                try:
                    print(f"Logo found at: {path}")
                    return Image.open(path)
                except Exception as e:
                    print(f"Error opening logo: {e}")
        print("Logo not found in static/images/ or media/")
        return None
    
    @staticmethod
    def _add_watermark(card, width, height):
        """Add DMS logo as watermark on front side centered"""
        try:
            logo = IDCardService._get_logo_image()
            if logo:
                logo = logo.convert('RGBA')
                logo_size = 300
                logo = logo.resize((logo_size, logo_size), Image.Resampling.LANCZOS)
                
                # Make logo semi-transparent (12% opacity)
                alpha = logo.split()[3]
                alpha = alpha.point(lambda p: int(p * 0.12))
                logo.putalpha(alpha)
                
                watermark_x = int((width - logo_size) / 2)
                watermark_y = int((height - logo_size) / 2)
                card.paste(logo, (watermark_x, watermark_y), logo)
                print("Watermark added")
            else:
                print("No logo for watermark")
        except Exception as e:
            print(f"Watermark error: {e}")
    
    @staticmethod
    def _generate_front_image(trader, qr_image):
        """Generate front side of ID card - High-Res Layout (1080x680)"""
        width, height = 1080, 680
        
        primary_color = "#1A5F7A"
        secondary_color = "#E8B30F"
        text_color = "#1A1A1A"
        secondary_text = "#555555"
        white = "#FFFFFF"
        light_bg = "#F5F8FA"
        border_color = "#D2DFE5"
        
        card = Image.new('RGB', (width, height), white)
        draw = ImageDraw.Draw(card)
        
        font_title = IDCardService._get_font(30, bold=True)
        font_subtitle = IDCardService._get_font(20, bold=False)
        font_panel_head = IDCardService._get_font(20, bold=True)
        font_label = IDCardService._get_font(18, bold=True)
        font_value = IDCardService._get_font(20, bold=False)
        font_small = IDCardService._get_font(16, bold=False)
        
        # Card Boundary Frame Border
        draw.rectangle([(0, 0), (width - 1, height - 1)], outline=border_color, width=2)
        
        # Header Container
        header_height = 116
        draw.rectangle([(0, 0), (width, header_height)], fill=primary_color)
        
        # ===== TITLES CENTERED =====
        title_text = "DIGITAL MICRO-LEVY SYSTEM"
        title_width = draw.textlength(title_text, font=font_title)
        draw.text((int((width - title_width) / 2), 24), title_text, fill=white, font=font_title)
        
        subtitle_text = "OFFICIAL TRADER IDENTIFICATION CARD"
        subtitle_width = draw.textlength(subtitle_text, font=font_subtitle)
        draw.text((int((width - subtitle_width) / 2), 68), subtitle_text, fill=white, font=font_subtitle)
        
        # Header separation ribbon
        draw.rectangle([(0, header_height), (width, header_height + 8)], fill=secondary_color)
        
        # Add watermark (centered, semi-transparent)
        IDCardService._add_watermark(card, width, height)
        
        start_y = header_height + 32
        left_col_x = 40
        photo_w, photo_h = 230, 250
        
        # ===== LEFT COLUMN: PHOTO FRAME =====
        draw.rectangle([(left_col_x, start_y), (left_col_x + photo_w, start_y + photo_h)], 
                       outline=primary_color, width=4)
        
        has_photo = False
        if trader.user.photo and trader.user.photo.path and os.path.exists(trader.user.photo.path):
            try:
                trader_photo = Image.open(trader.user.photo.path)
                trader_photo = trader_photo.resize((photo_w - 8, photo_h - 8), Image.Resampling.LANCZOS)
                trader_photo = trader_photo.convert('RGB')
                card.paste(trader_photo, (left_col_x + 4, start_y + 4))
                has_photo = True
            except:
                pass
                
        if not has_photo:
            draw.rectangle([(left_col_x + 4, start_y + 4), (left_col_x + photo_w - 4, start_y + photo_h - 4)], fill="#ECF2F5")
            photo_text = "NO PHOTO"
            photo_text_width = draw.textlength(photo_text, font=font_panel_head)
            draw.text((left_col_x + int((photo_w - photo_text_width) / 2), start_y + 110), 
                      photo_text, fill=primary_color, font=font_panel_head)
            
        # ===== LEFT COLUMN BOTTOM: QR CODE WRAPPER =====
        qr_box_y = start_y + photo_h + 24
        qr_size = 180
        
        draw.rectangle([(left_col_x, qr_box_y), (left_col_x + photo_w, qr_box_y + qr_size + 28)], 
                       fill=light_bg, outline=border_color, width=2)
        
        qr_resized = qr_image.resize((qr_size, qr_size), Image.Resampling.LANCZOS)
        qr_px = left_col_x + int((photo_w - qr_size) / 2)
        card.paste(qr_resized, (qr_px, qr_box_y + 10))
        
        scan_lbl = "SCAN TO VERIFY"
        scan_w = draw.textlength(scan_lbl, font=font_small)
        draw.text((left_col_x + int((photo_w - scan_w) / 2), qr_box_y + qr_size + 14), 
                  scan_lbl, fill=primary_color, font=font_small)
        
        # ===== RIGHT COLUMN: TRADER INFORMATION GRID =====
        info_x = left_col_x + photo_w + 36
        info_w = width - info_x - 40
        info_h = photo_h + qr_size + 28
        
        draw.rectangle([(info_x, start_y), (info_x + info_w, start_y + info_h)], 
                       fill=light_bg, outline=border_color, width=2)
        
        panel_title = "TRADER DETAILS"
        panel_title_width = draw.textlength(panel_title, font=font_panel_head)
        draw.text((info_x + int((info_w - panel_title_width) / 2), start_y + 20), 
                  panel_title, fill=primary_color, font=font_panel_head)
        draw.line([(info_x + 24, start_y + 50), (info_x + info_w - 24, start_y + 50)], fill=secondary_color, width=2)
        
        info_fields = [
            ("Full Name", trader.user.full_name[:28]),
            ("Trader ID", trader.trader_id_code),
            ("Phone Number", trader.user.phone_number if trader.user.phone_number else "N/A"),
            ("Business Type", trader.get_business_type_display()[:26]),
            ("Physical Setup", trader.get_physical_setup_display()[:26]),
            ("Location Zone", trader.location[:24] + ("..." if len(trader.location) > 24 else "")),
            ("Registration", trader.registration_date.strftime("%d/%m/%Y")),
        ]
        
        y_offset = start_y + 68
        row_height = 50
        label_gap_w = 196
        
        for label, value in info_fields:
            draw.text((info_x + 24, y_offset), f"{label}:", fill=secondary_text, font=font_label)
            draw.text((info_x + 24 + label_gap_w, y_offset), str(value), fill=text_color, font=font_value)
            y_offset += row_height
            
        draw.line([(40, height - 24), (width - 40, height - 24)], fill="#EBEBEB", width=2)
        
        return card
    
    @staticmethod
    def _generate_back_image(trader, card_number):
        """Generate back side of ID card - High-Res Layout (1080x680)"""
        width, height = 1080, 680
        
        white = "#FFFFFF"
        text_color = "#222222"
        secondary_text = "#555555"
        primary_color = "#1A5F7A"
        secondary_color = "#E8B30F"
        border_color = "#D2DFE5"
        light_bg = "#F8FAFC"
        
        card = Image.new('RGB', (width, height), white)
        draw = ImageDraw.Draw(card)
        
        font_section = IDCardService._get_font(22, bold=True)
        font_cert = IDCardService._get_font(20, bold=False)
        font_meta_lbl = IDCardService._get_font(16, bold=True)
        font_meta_val = IDCardService._get_font(20, bold=False)
        font_num_val = IDCardService._get_font(22, bold=True)
        font_footer = IDCardService._get_font(16, bold=False)
        
        # Card Boundary Frame Border
        draw.rectangle([(0, 0), (width - 1, height - 1)], outline=border_color, width=2)
        
        # Design system geometric colored accent bars at the top
        draw.rectangle([(0, 0), (width, 12)], fill=primary_color)
        draw.rectangle([(0, 12), (width, 18)], fill=secondary_color)
        
        # ===== CERTIFICATION TERMS & REGULATIONS SECTION =====
        cert_y = 60
        cert_title = "TERMS AND CONDITIONS"
        cert_title_width = draw.textlength(cert_title, font=font_section)
        draw.text((int((width - cert_title_width) / 2), cert_y), cert_title, fill=primary_color, font=font_section)
        
        terms = [
            "1. This card remains the exclusive property of Zanzibar Municipal Council.",
            "2. The holder is authorized to operate under designated local legal jurisdictions.",
            "3. This confirmation module is non-transferable and must be displayed on request.",
            "4. Loss of this document must be reported to the revenue department instantly."
        ]
        
        text_y = cert_y + 40
        for line in terms:
            draw.text((60, text_y), line, fill=text_color, font=font_cert)
            text_y += 36
            
        # Middle breakdown split row line
        draw.line([(50, text_y + 16), (width - 50, text_y + 16)], fill=border_color, width=2)
        
        # ===== METADATA GRID PANELS =====
        grid_y = text_y + 44
        col_width = int((width - 140) / 2)
        
        issue_date = timezone.now().date()
        expiry_date = issue_date + timedelta(days=365)
        
        # Left Panel Box Structure
        left_col_x = 70
        draw.rectangle([(left_col_x - 20, grid_y - 12), (left_col_x + col_width - 10, grid_y + 148)], 
                       fill=light_bg, outline="#E5EDF0", width=2)
                       
        draw.text((left_col_x, grid_y), "CARD NUMBER", fill=secondary_text, font=font_meta_lbl)
        draw.text((left_col_x, grid_y + 26), card_number, fill=primary_color, font=font_num_val)
        
        draw.text((left_col_x, grid_y + 80), "CARD STATUS", fill=secondary_text, font=font_meta_lbl)
        draw.text((left_col_x, grid_y + 106), "ACTIVE", fill=text_color, font=font_section)
        
        # Right Panel Box Structure
        right_col_x = left_col_x + col_width + 20
        draw.rectangle([(right_col_x - 20, grid_y - 12), (right_col_x + col_width - 10, grid_y + 148)], 
                       fill=light_bg, outline="#E5EDF0", width=2)
                       
        draw.text((right_col_x, grid_y), "DATE OF ISSUE", fill=secondary_text, font=font_meta_lbl)
        draw.text((right_col_x, grid_y + 26), issue_date.strftime("%d %B %Y"), fill=text_color, font=font_meta_val)
        
        draw.text((right_col_x, grid_y + 80), "DATE OF EXPIRATION", fill=secondary_text, font=font_meta_lbl)
        draw.text((right_col_x, grid_y + 106), expiry_date.strftime("%d %B %Y"), fill=text_color, font=font_meta_val)
        
        # ===== AUTHORITY FOOTER SECTION =====
        footer_y = grid_y + 184
        draw.line([(50, footer_y - 20), (width - 50, footer_y - 20)], fill=border_color, width=2)
        
        lbl_authority = "ISSUED BY AUTHORITY OF:"
        lbl_auth_w = draw.textlength(lbl_authority, font=font_meta_lbl)
        draw.text((int((width - lbl_auth_w) / 2), footer_y), lbl_authority, fill=secondary_text, font=font_meta_lbl)
        
        council_txt = "Zanzibar Municipal Council"
        council_w = draw.textlength(council_txt, font=font_section)
        draw.text((int((width - council_w) / 2), footer_y + 26), council_txt, fill=primary_color, font=font_section)
        
        dept_txt = "Department of Revenue and Local Levy Collection"
        dept_w = draw.textlength(dept_txt, font=font_footer)
        draw.text((int((width - dept_w) / 2), footer_y + 56), dept_txt, fill=secondary_text, font=font_footer)
        
        # Decorative base ribbon matching theme style colors
        draw.rectangle([(0, height - 12), (width, height)], fill=primary_color)
        
        return card