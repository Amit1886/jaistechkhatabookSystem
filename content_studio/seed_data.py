"""
content_studio/seed_data.py
Populates high-quality, editable starter DesignTemplate collection with real rendered thumbnails.
"""
from __future__ import annotations

import io
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from content_studio.models import BrandKit, DesignTemplate
from commerce.models import Product


STARTER_TEMPLATES = [
    {
        "slug": "restaurant-food-offer",
        "title": "Gourmet Burger Special 20% Off",
        "category": "Restaurant and Food",
        "subcategory": "Restaurant",
        "tags": ["food", "burger", "offer", "discount", "restaurant"],
        "industry": "Food & Beverage",
        "language": "en",
        "orientation": "square",
        "width": 1080,
        "height": 1080,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#18181B",
        "elements": [
            {
                "element_type": "shape",
                "x": 60, "y": 60, "width": 960, "height": 960, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#27272A", "shape": "rounded", "border_radius": 24, "stroke": "#F59E0B", "stroke_width": 4},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 100, "y": 120, "width": 880, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "🍔 CHEF SPECIAL OFFER",
                "style": {"font_size": 42, "font_weight": "700", "color": "#F59E0B", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 100, "y": 220, "width": 880, "height": 160, "rotation": 0, "opacity": 1.0,
                "content": "SMOKED CRISPY BURGER COMBO",
                "style": {"font_size": 52, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 340, "y": 420, "width": 400, "height": 120, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#EF4444", "shape": "rounded", "border_radius": 16},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 360, "y": 450, "width": 360, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "FLAT 20% DISCOUNT",
                "style": {"font_size": 36, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 100, "y": 600, "width": 880, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "Fresh Brioche Bun • Double Patty • Secret Sauce",
                "style": {"font_size": 32, "font_weight": "400", "color": "#D4D4D8", "text_align": "center"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 100, "y": 720, "width": 880, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "Starting at only ₹249 (Was ₹320)",
                "style": {"font_size": 40, "font_weight": "700", "color": "#10B981", "text_align": "center"},
                "z_index": 7
            },
            {
                "element_type": "shape",
                "x": 290, "y": 840, "width": 500, "height": 90, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#F59E0B", "shape": "rounded", "border_radius": 45},
                "z_index": 8
            },
            {
                "element_type": "text",
                "x": 310, "y": 865, "width": 460, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "ORDER NOW ON WHATSAPP",
                "style": {"font_size": 30, "font_weight": "700", "color": "#000000", "text_align": "center"},
                "z_index": 9
            }
        ]
    },
    {
        "slug": "grocery-store-promotion",
        "title": "Super Grocery Weekend Mega Deals",
        "category": "Product Promotions",
        "subcategory": "Grocery",
        "tags": ["grocery", "supermarket", "atta", "dal", "oil", "weekend"],
        "industry": "Retail & Supermarket",
        "language": "en",
        "orientation": "square",
        "width": 1080,
        "height": 1080,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#064E3B",
        "elements": [
            {
                "element_type": "shape",
                "x": 40, "y": 40, "width": 1000, "height": 1000, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#022C22", "shape": "rounded", "border_radius": 28, "stroke": "#34D399", "stroke_width": 3},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 100, "width": 920, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "🛒 WEEKEND SUPER SAVER MART",
                "style": {"font_size": 36, "font_weight": "700", "color": "#6EE7B7", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 200, "width": 920, "height": 150, "rotation": 0, "opacity": 1.0,
                "content": "UP TO 40% OFF ON MONTHLY GROCERY",
                "style": {"font_size": 50, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 120, "y": 400, "width": 840, "height": 380, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#065F46", "shape": "rounded", "border_radius": 18},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 160, "y": 430, "width": 760, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🌾 Premium Chakki Atta 10kg - ₹340 (MRP ₹420)",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 160, "y": 510, "width": 760, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🫒 Pure Mustard Oil 1L - ₹135 (MRP ₹175)",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 160, "y": 590, "width": 760, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🍚 Basmati Rice Royal 5kg - ₹499 (MRP ₹650)",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 7
            },
            {
                "element_type": "text",
                "x": 160, "y": 670, "width": 760, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🚚 Free Home Delivery on orders above ₹999",
                "style": {"font_size": 30, "font_weight": "700", "color": "#FBBF24", "text_align": "left"},
                "z_index": 8
            },
            {
                "element_type": "text",
                "x": 80, "y": 860, "width": 920, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "Call / WhatsApp to Order: +91 98765 43210",
                "style": {"font_size": 34, "font_weight": "700", "color": "#34D399", "text_align": "center"},
                "z_index": 9
            }
        ]
    },
    {
        "slug": "wholesale-product-advertisement",
        "title": "B2B Wholesale Bulk Inventory Supply",
        "category": "Business and Branding",
        "subcategory": "B2B Wholesale",
        "tags": ["wholesale", "b2b", "bulk", "distribution", "gst"],
        "industry": "Wholesale & Distribution",
        "language": "en",
        "orientation": "portrait",
        "width": 1080,
        "height": 1350,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#0F172A",
        "elements": [
            {
                "element_type": "shape",
                "x": 50, "y": 50, "width": 980, "height": 1250, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#1E293B", "shape": "rounded", "border_radius": 20, "stroke": "#38BDF8", "stroke_width": 4},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 110, "width": 920, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "DIRECT FACTORY TO RETAILER",
                "style": {"font_size": 32, "font_weight": "700", "color": "#38BDF8", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 200, "width": 920, "height": 180, "rotation": 0, "opacity": 1.0,
                "content": "WHOLESALE BULK SUPPLY\nAT UNBEATABLE RATES",
                "style": {"font_size": 48, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 100, "y": 420, "width": 880, "height": 450, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#334155", "shape": "rounded", "border_radius": 16},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 140, "y": 460, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "✔ 100% Genuine Certified Stock",
                "style": {"font_size": 34, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 140, "y": 540, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "✔ Same-day Dispatch across India",
                "style": {"font_size": 34, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 140, "y": 620, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "✔ GST Input Tax Credit Invoices",
                "style": {"font_size": 34, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 7
            },
            {
                "element_type": "text",
                "x": 140, "y": 700, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "✔ Minimum Order Quantity: 50 Units",
                "style": {"font_size": 34, "font_weight": "600", "color": "#FBBF24", "text_align": "left"},
                "z_index": 8
            },
            {
                "element_type": "shape",
                "x": 260, "y": 960, "width": 560, "height": 100, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#0284C7", "shape": "rounded", "border_radius": 50},
                "z_index": 9
            },
            {
                "element_type": "text",
                "x": 280, "y": 990, "width": 520, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "REQUEST WHOLESALE CATALOG",
                "style": {"font_size": 30, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 10
            },
            {
                "element_type": "text",
                "x": 80, "y": 1130, "width": 920, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "Verified B2B Supplier • Jaistech Khatabook System",
                "style": {"font_size": 28, "font_weight": "500", "color": "#94A3B8", "text_align": "center"},
                "z_index": 11
            }
        ]
    },
    {
        "slug": "festival-greeting",
        "title": "Diwali Festival Grand Celebration",
        "category": "Events and Festivals",
        "subcategory": "Festive",
        "tags": ["festival", "diwali", "celebration", "greeting", "holiday"],
        "industry": "Gifts & Lifestyle",
        "language": "hi",
        "orientation": "square",
        "width": 1080,
        "height": 1080,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#4A044E",
        "elements": [
            {
                "element_type": "shape",
                "x": 40, "y": 40, "width": 1000, "height": 1000, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#701A75", "shape": "rounded", "border_radius": 28, "stroke": "#FACC15", "stroke_width": 5},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 120, "width": 920, "height": 90, "rotation": 0, "opacity": 1.0,
                "content": "✨ शुभ दीपावली ✨",
                "style": {"font_size": 56, "font_weight": "700", "color": "#FACC15", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 250, "width": 920, "height": 160, "rotation": 0, "opacity": 1.0,
                "content": "HAPPY DIWALI\nMAY PROSPERITY LIGHT YOUR WAY",
                "style": {"font_size": 44, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 120, "y": 480, "width": 840, "height": 300, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#86198F", "shape": "rounded", "border_radius": 20},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 160, "y": 520, "width": 760, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "दीपावली के इस पावन पर्व पर",
                "style": {"font_size": 36, "font_weight": "600", "color": "#FDE047", "text_align": "center"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 160, "y": 620, "width": 760, "height": 100, "rotation": 0, "opacity": 1.0,
                "content": "आपके और आपके परिवार के लिए सुख, शांति एवं समृद्धि की कामना करते हैं।",
                "style": {"font_size": 30, "font_weight": "400", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 80, "y": 860, "width": 920, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "Warm Regards from {{business_name}}",
                "style": {"font_size": 34, "font_weight": "700", "color": "#FACC15", "text_align": "center"},
                "z_index": 7
            }
        ]
    },
    {
        "slug": "business-opening-announcement",
        "title": "Grand Opening New Store Launch",
        "category": "Business and Branding",
        "subcategory": "Opening",
        "tags": ["opening", "launch", "invitation", "store", "announcement"],
        "industry": "Retail & Lifestyle",
        "language": "en",
        "orientation": "square",
        "width": 1080,
        "height": 1080,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#0C4A6E",
        "elements": [
            {
                "element_type": "shape",
                "x": 50, "y": 50, "width": 980, "height": 980, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#075985", "shape": "rounded", "border_radius": 24, "stroke": "#38BDF8", "stroke_width": 4},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 120, "width": 920, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "🎉 YOU ARE CORDIALLY INVITED",
                "style": {"font_size": 36, "font_weight": "700", "color": "#BAE6FD", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 230, "width": 920, "height": 160, "rotation": 0, "opacity": 1.0,
                "content": "GRAND STORE OPENING\nFLAGSHIP OUTLET",
                "style": {"font_size": 52, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 240, "y": 450, "width": 600, "height": 120, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#F59E0B", "shape": "rounded", "border_radius": 20},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 260, "y": 480, "width": 560, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "FREE GIFTS FOR FIRST 100 SHOPPERS",
                "style": {"font_size": 30, "font_weight": "700", "color": "#000000", "text_align": "center"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 100, "y": 640, "width": 880, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "📍 Main Commercial Market, City Center",
                "style": {"font_size": 34, "font_weight": "600", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 100, "y": 740, "width": 880, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "🗓️ Opening Date: This Saturday, 10:00 AM Onwards",
                "style": {"font_size": 32, "font_weight": "500", "color": "#E0F2FE", "text_align": "center"},
                "z_index": 7
            },
            {
                "element_type": "text",
                "x": 100, "y": 860, "width": 880, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "Call for directions: {{phone}}",
                "style": {"font_size": 32, "font_weight": "700", "color": "#38BDF8", "text_align": "center"},
                "z_index": 8
            }
        ]
    },
    {
        "slug": "product-launch",
        "title": "Next-Gen Smart Gadget Launch",
        "category": "Product Promotions",
        "subcategory": "Electronics",
        "tags": ["gadget", "smart", "watch", "electronics", "launch"],
        "industry": "Electronics",
        "language": "en",
        "orientation": "square",
        "width": 1080,
        "height": 1080,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#111827",
        "elements": [
            {
                "element_type": "shape",
                "x": 40, "y": 40, "width": 1000, "height": 1000, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#1F2937", "shape": "rounded", "border_radius": 24, "stroke": "#6366F1", "stroke_width": 4},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 100, "width": 920, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "⚡ INTRODUCING THE ALL-NEW",
                "style": {"font_size": 32, "font_weight": "700", "color": "#818CF8", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 190, "width": 920, "height": 160, "rotation": 0, "opacity": 1.0,
                "content": "PRO ULTRA SMART WATCH\nSERIES 9",
                "style": {"font_size": 52, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 120, "y": 400, "width": 840, "height": 340, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#374151", "shape": "rounded", "border_radius": 16},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 160, "y": 440, "width": 760, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🔹 2.1-inch AMOLED HD Always-on Display",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 160, "y": 520, "width": 760, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🔹 Wireless Fast Charging & 7-Day Battery",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 160, "y": 600, "width": 760, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🔹 Bluetooth Calling & Health Tracker Pro",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 7
            },
            {
                "element_type": "text",
                "x": 80, "y": 790, "width": 920, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "Launch Price: ₹1,999 Only (MRP ₹4,999)",
                "style": {"font_size": 42, "font_weight": "700", "color": "#10B981", "text_align": "center"},
                "z_index": 8
            },
            {
                "element_type": "shape",
                "x": 300, "y": 890, "width": 480, "height": 90, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#6366F1", "shape": "rounded", "border_radius": 45},
                "z_index": 9
            },
            {
                "element_type": "text",
                "x": 320, "y": 915, "width": 440, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "PRE-ORDER NOW",
                "style": {"font_size": 32, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 10
            }
        ]
    },
    {
        "slug": "discount-sale",
        "title": "Mega Clearance Sale 50% Off",
        "category": "Sale and Discount",
        "subcategory": "Sale",
        "tags": ["sale", "discount", "clearance", "offer", "flash"],
        "industry": "Fashion & Retail",
        "language": "en",
        "orientation": "square",
        "width": 1080,
        "height": 1080,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#7F1D1D",
        "elements": [
            {
                "element_type": "shape",
                "x": 40, "y": 40, "width": 1000, "height": 1000, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#991B1B", "shape": "rounded", "border_radius": 24, "stroke": "#FACC15", "stroke_width": 5},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 100, "width": 920, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "🔥 LIMITED TIME FLASH SALE 🔥",
                "style": {"font_size": 42, "font_weight": "700", "color": "#FACC15", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 210, "width": 920, "height": 200, "rotation": 0, "opacity": 1.0,
                "content": "MEGA DISCOUNT\nFLAT 50% OFF",
                "style": {"font_size": 64, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 160, "y": 480, "width": 760, "height": 260, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#450A0A", "shape": "rounded", "border_radius": 18},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 200, "y": 520, "width": 680, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "On All Apparel, Footwear & Accessories",
                "style": {"font_size": 36, "font_weight": "600", "color": "#FECACA", "text_align": "center"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 200, "y": 620, "width": 680, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "Use Code: SAVE50 at Checkout",
                "style": {"font_size": 36, "font_weight": "700", "color": "#FACC15", "text_align": "center"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 80, "y": 800, "width": 920, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "Valid till Sunday Midnight Only • Stock is Limited",
                "style": {"font_size": 30, "font_weight": "500", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 7
            },
            {
                "element_type": "shape",
                "x": 300, "y": 890, "width": 480, "height": 90, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#FACC15", "shape": "rounded", "border_radius": 45},
                "z_index": 8
            },
            {
                "element_type": "text",
                "x": 320, "y": 915, "width": 440, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "SHOP THE SALE NOW",
                "style": {"font_size": 30, "font_weight": "700", "color": "#000000", "text_align": "center"},
                "z_index": 9
            }
        ]
    },
    {
        "slug": "coaching-education-promotion",
        "title": "Admissions Open Coaching Academy",
        "category": "Flyers",
        "subcategory": "Education",
        "tags": ["coaching", "education", "admissions", "classes", "tuition"],
        "industry": "Education & Coaching",
        "language": "en",
        "orientation": "portrait",
        "width": 1080,
        "height": 1350,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#1E1B4B",
        "elements": [
            {
                "element_type": "shape",
                "x": 40, "y": 40, "width": 1000, "height": 1270, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#312E81", "shape": "rounded", "border_radius": 24, "stroke": "#818CF8", "stroke_width": 4},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 100, "width": 920, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "🎓 ADMISSIONS OPEN 2026-27",
                "style": {"font_size": 36, "font_weight": "700", "color": "#A5B4FC", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 200, "width": 920, "height": 180, "rotation": 0, "opacity": 1.0,
                "content": "EXCEL IN BOARD EXAMS\n& COMPETITIVE TESTS",
                "style": {"font_size": 48, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 100, "y": 430, "width": 880, "height": 450, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#4338CA", "shape": "rounded", "border_radius": 18},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 140, "y": 470, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "📚 Classes: 8th to 12th (CBSE & State Board)",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 140, "y": 550, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🔬 Science, Mathematics, Commerce & Computer",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 140, "y": 630, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "👨‍🏫 Experienced Subject Mentors & Small Batches",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 7
            },
            {
                "element_type": "text",
                "x": 140, "y": 710, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "📝 Weekly Mock Tests & Personalized Doubt Sessions",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FACC15", "text_align": "left"},
                "z_index": 8
            },
            {
                "element_type": "shape",
                "x": 260, "y": 960, "width": 560, "height": 100, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#F59E0B", "shape": "rounded", "border_radius": 50},
                "z_index": 9
            },
            {
                "element_type": "text",
                "x": 280, "y": 990, "width": 520, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "BOOK 3-DAYS FREE DEMO",
                "style": {"font_size": 32, "font_weight": "700", "color": "#000000", "text_align": "center"},
                "z_index": 10
            },
            {
                "element_type": "text",
                "x": 80, "y": 1130, "width": 920, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "Inquiry: +91 98765 43210 • Batch Starts 1st Next Month",
                "style": {"font_size": 30, "font_weight": "600", "color": "#C7D2FE", "text_align": "center"},
                "z_index": 11
            }
        ]
    },
    {
        "slug": "youtube-thumbnail",
        "title": "High CTR YouTube Video Thumbnail",
        "category": "YouTube Thumbnails",
        "subcategory": "Thumbnail",
        "tags": ["youtube", "thumbnail", "ctr", "video", "youtube-shorts"],
        "industry": "Media & Content",
        "language": "en",
        "orientation": "landscape",
        "width": 1280,
        "height": 720,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#0F172A",
        "elements": [
            {
                "element_type": "shape",
                "x": 20, "y": 20, "width": 1240, "height": 680, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#1E1B4B", "shape": "rounded", "border_radius": 16, "stroke": "#EF4444", "stroke_width": 6},
                "z_index": 1
            },
            {
                "element_type": "shape",
                "x": 60, "y": 60, "width": 380, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#DC2626", "shape": "rounded", "border_radius": 12},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 80, "width": 340, "height": 50, "rotation": 0, "opacity": 1.0,
                "content": "STEP-BY-STEP GUIDE",
                "style": {"font_size": 28, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "text",
                "x": 60, "y": 180, "width": 860, "height": 220, "rotation": 0, "opacity": 1.0,
                "content": "SCALE TO 100K/MO\nWITH ZERO ADS!",
                "style": {"font_size": 68, "font_weight": "700", "color": "#FACC15", "text_align": "left"},
                "z_index": 4
            },
            {
                "element_type": "shape",
                "x": 60, "y": 450, "width": 560, "height": 110, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#10B981", "shape": "rounded", "border_radius": 14},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 80, "y": 480, "width": 520, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🔥 2026 PROVEN BLUEPRINT",
                "style": {"font_size": 34, "font_weight": "700", "color": "#000000", "text_align": "center"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 60, "y": 600, "width": 860, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "Full Masterclass • Watch Before It Gets Removed",
                "style": {"font_size": 28, "font_weight": "500", "color": "#E2E8F0", "text_align": "left"},
                "z_index": 7
            }
        ]
    },
    {
        "slug": "instagram-reel-cover",
        "title": "Viral Instagram Reel Video Cover",
        "category": "Instagram Stories and Reels",
        "subcategory": "Reel Cover",
        "tags": ["reel", "instagram", "story", "cover", "viral"],
        "industry": "Social Media",
        "language": "en",
        "orientation": "portrait",
        "width": 1080,
        "height": 1920,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#09090B",
        "elements": [
            {
                "element_type": "shape",
                "x": 40, "y": 40, "width": 1000, "height": 1840, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#18181B", "shape": "rounded", "border_radius": 32, "stroke": "#EC4899", "stroke_width": 4},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 200, "width": 920, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "✨ REEL VIRAL SECRETS",
                "style": {"font_size": 38, "font_weight": "700", "color": "#F472B6", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 380, "width": 920, "height": 300, "rotation": 0, "opacity": 1.0,
                "content": "3 MISTAKES\nSTOPPING YOUR\nBUSINESS REELS",
                "style": {"font_size": 60, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 160, "y": 800, "width": 760, "height": 400, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#27272A", "shape": "rounded", "border_radius": 24},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 200, "y": 860, "width": 680, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "❌ Weak First 3-Second Hook",
                "style": {"font_size": 36, "font_weight": "600", "color": "#F87171", "text_align": "left"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 200, "y": 960, "width": 680, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "❌ No Clear WhatsApp CTA",
                "style": {"font_size": 36, "font_weight": "600", "color": "#F87171", "text_align": "left"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 200, "y": 1060, "width": 680, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "❌ Blurry Cover Artwork",
                "style": {"font_size": 36, "font_weight": "600", "color": "#F87171", "text_align": "left"},
                "z_index": 7
            },
            {
                "element_type": "shape",
                "x": 240, "y": 1400, "width": 600, "height": 110, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#EC4899", "shape": "rounded", "border_radius": 55},
                "z_index": 8
            },
            {
                "element_type": "text",
                "x": 260, "y": 1435, "width": 560, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "TAP TO WATCH FULL REEL",
                "style": {"font_size": 34, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 9
            }
        ]
    },
    {
        "slug": "real-estate-advertisement",
        "title": "Luxury Villa & Apartment Showcase",
        "category": "Posters",
        "subcategory": "Real Estate",
        "tags": ["real estate", "property", "villa", "apartment", "luxury"],
        "industry": "Real Estate",
        "language": "en",
        "orientation": "portrait",
        "width": 1080,
        "height": 1350,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#1C1917",
        "elements": [
            {
                "element_type": "shape",
                "x": 40, "y": 40, "width": 1000, "height": 1270, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#292524", "shape": "rounded", "border_radius": 24, "stroke": "#D97706", "stroke_width": 4},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 100, "width": 920, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "EXCLUSIVE RESIDENTIAL GATED ENCLAVE",
                "style": {"font_size": 30, "font_weight": "700", "color": "#FBBF24", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 190, "width": 920, "height": 160, "rotation": 0, "opacity": 1.0,
                "content": "ROYAL GREEN VILLA\n& APARTMENTS",
                "style": {"font_size": 52, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 100, "y": 400, "width": 880, "height": 420, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#44403C", "shape": "rounded", "border_radius": 18},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 140, "y": 440, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🏰 3 & 4 BHK Ultra-luxury Ready to Move",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 140, "y": 520, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🏊 Infinity Swimming Pool & Clubhouse",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 140, "y": 600, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🌳 70% Lush Green Landscaped Open Area",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 7
            },
            {
                "element_type": "text",
                "x": 140, "y": 680, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🛣️ 5 Minutes from Expressway & Metro Station",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FDE68A", "text_align": "left"},
                "z_index": 8
            },
            {
                "element_type": "text",
                "x": 80, "y": 880, "width": 920, "height": 80, "rotation": 0, "opacity": 1.0,
                "content": "Starting ₹85 Lakhs* • Bank Loan Approved",
                "style": {"font_size": 38, "font_weight": "700", "color": "#34D399", "text_align": "center"},
                "z_index": 9
            },
            {
                "element_type": "shape",
                "x": 260, "y": 990, "width": 560, "height": 100, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#D97706", "shape": "rounded", "border_radius": 50},
                "z_index": 10
            },
            {
                "element_type": "text",
                "x": 280, "y": 1020, "width": 520, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "SCHEDULE SITE VISIT",
                "style": {"font_size": 32, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 11
            }
        ]
    },
    {
        "slug": "general-business-flyer",
        "title": "Corporate Professional Services Flyer",
        "category": "Flyers",
        "subcategory": "Corporate",
        "tags": ["corporate", "services", "business", "flyer", "consulting"],
        "industry": "Professional Services",
        "language": "en",
        "orientation": "portrait",
        "width": 1080,
        "height": 1350,
        "is_public": True,
        "is_recommended": True,
        "is_featured": True,
        "bg_color": "#0B1329",
        "elements": [
            {
                "element_type": "shape",
                "x": 40, "y": 40, "width": 1000, "height": 1270, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#1C2A4A", "shape": "rounded", "border_radius": 24, "stroke": "#3B82F6", "stroke_width": 4},
                "z_index": 1
            },
            {
                "element_type": "text",
                "x": 80, "y": 110, "width": 920, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "TRUSTED BUSINESS ADVISORY",
                "style": {"font_size": 32, "font_weight": "700", "color": "#60A5FA", "text_align": "center"},
                "z_index": 2
            },
            {
                "element_type": "text",
                "x": 80, "y": 200, "width": 920, "height": 180, "rotation": 0, "opacity": 1.0,
                "content": "GROW YOUR ENTERPRISE\nWITH CONFIDENCE",
                "style": {"font_size": 48, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 3
            },
            {
                "element_type": "shape",
                "x": 100, "y": 420, "width": 880, "height": 450, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#253863", "shape": "rounded", "border_radius": 18},
                "z_index": 4
            },
            {
                "element_type": "text",
                "x": 140, "y": 460, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "📊 GST Compliance, Audit & Tax Filing",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 5
            },
            {
                "element_type": "text",
                "x": 140, "y": 540, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "💼 Cloud ERP & Khatabook Automation",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 6
            },
            {
                "element_type": "text",
                "x": 140, "y": 620, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "📈 Digital Marketing & Lead Generation",
                "style": {"font_size": 32, "font_weight": "600", "color": "#FFFFFF", "text_align": "left"},
                "z_index": 7
            },
            {
                "element_type": "text",
                "x": 140, "y": 700, "width": 800, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "🛡️ 10+ Years Helping 500+ Indian Businesses",
                "style": {"font_size": 32, "font_weight": "600", "color": "#93C5FD", "text_align": "left"},
                "z_index": 8
            },
            {
                "element_type": "shape",
                "x": 260, "y": 960, "width": 560, "height": 100, "rotation": 0, "opacity": 1.0,
                "content": "",
                "style": {"fill": "#2563EB", "shape": "rounded", "border_radius": 50},
                "z_index": 9
            },
            {
                "element_type": "text",
                "x": 280, "y": 990, "width": 520, "height": 60, "rotation": 0, "opacity": 1.0,
                "content": "GET FREE CONSULTATION",
                "style": {"font_size": 32, "font_weight": "700", "color": "#FFFFFF", "text_align": "center"},
                "z_index": 10
            },
            {
                "element_type": "text",
                "x": 80, "y": 1130, "width": 920, "height": 70, "rotation": 0, "opacity": 1.0,
                "content": "Call / WhatsApp: +91 98765 43210 • info@jaistech.com",
                "style": {"font_size": 30, "font_weight": "500", "color": "#94A3B8", "text_align": "center"},
                "z_index": 11
            }
        ]
    }
]


def render_template_thumbnail(t_data: dict) -> bytes:
    """Renders a real high-resolution PIL thumbnail for the starter template."""
    w, h = t_data["width"], t_data["height"]
    img = Image.new("RGBA", (w, h), t_data["bg_color"])
    draw = ImageDraw.Draw(img)

    def get_font(size):
        for font_name in ("arial.ttf", "DejaVuSans.ttf", "segoeui.ttf", "calibri.ttf"):
            try:
                return ImageFont.truetype(font_name, size)
            except Exception:
                continue
        return ImageFont.load_default()

    for el in sorted(t_data["elements"], key=lambda x: x["z_index"]):
        el_type = el["element_type"]
        x, y, ew, eh = int(el["x"]), int(el["y"]), int(el["width"]), int(el["height"])
        style = el.get("style", {})

        if el_type == "shape":
            fill = style.get("fill", "#2563EB")
            stroke = style.get("stroke")
            stroke_width = int(style.get("stroke_width", 0))
            radius = int(style.get("border_radius", 0))
            if radius > 0:
                draw.rounded_rectangle(
                    [x, y, x + ew, y + eh],
                    radius=radius,
                    fill=fill,
                    outline=stroke if stroke_width else None,
                    width=stroke_width
                )
            else:
                draw.rectangle(
                    [x, y, x + ew, y + eh],
                    fill=fill,
                    outline=stroke if stroke_width else None,
                    width=stroke_width
                )
        elif el_type == "text":
            text = el.get("content", "")
            font_size = int(style.get("font_size", 32))
            font = get_font(font_size)
            color = style.get("color", "#FFFFFF")
            align = style.get("text_align", "left")

            lines = text.split("\n")
            line_height = font_size * 1.2
            total_text_h = len(lines) * line_height
            curr_y = y + (eh - total_text_h) / 2 if eh > total_text_h else y

            for line in lines:
                try:
                    bbox = draw.textbbox((0, 0), line, font=font)
                    line_w = bbox[2] - bbox[0]
                except Exception:
                    line_w = len(line) * (font_size * 0.5)

                if align == "center":
                    line_x = x + (ew - line_w) / 2
                elif align == "right":
                    line_x = x + ew - line_w
                else:
                    line_x = x

                draw.text((line_x, curr_y), line, fill=color, font=font)
                curr_y += line_height

    # Resize cleanly to standard thumbnail dimensions (480px width)
    thumb_w = 480
    thumb_h = int(h * (thumb_w / w))
    thumb = img.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)

    output = io.BytesIO()
    thumb.convert("RGB").save(output, format="JPEG", quality=90)
    return output.getvalue()


def seed_starter_templates(owner=None) -> list[DesignTemplate]:
    """Idempotently seeds all starter templates with genuine rendered thumbnails."""
    if owner is None:
        User = get_user_model()
        owner = User.objects.filter(is_superuser=True).first() or User.objects.first()

    created_templates = []
    templates_dir = Path(settings.MEDIA_ROOT) / "templates"
    templates_dir.mkdir(parents=True, exist_ok=True)

    for item in STARTER_TEMPLATES:
        config = {
            "scene": {
                "width": item["width"],
                "height": item["height"],
                "background_color": item["bg_color"],
                "elements": item["elements"],
                "pages": [{"name": "Page 1", "width": item["width"], "height": item["height"], "order": 0}],
                "metadata": {
                    "template_slug": item["slug"],
                    "starter_library": True
                }
            }
        }

        # Check if template already exists by title
        template = DesignTemplate.objects.filter(title=item["title"]).first()

        thumb_bytes = render_template_thumbnail(item)
        file_name = f"starter_{item['slug']}.jpg"

        if not template:
            template = DesignTemplate(
                title=item["title"],
                owner=owner,
                category=item["category"],
                subcategory=item["subcategory"],
                tags=item["tags"],
                industry=item["industry"],
                language=item["language"],
                orientation=item["orientation"],
                width=item["width"],
                height=item["height"],
                config=config,
                description=f"Professional editable template for {item['category']}.",
                status=DesignTemplate.Status.PUBLISHED,
                is_public=item["is_public"],
                is_recommended=item["is_recommended"],
                is_featured=item["is_featured"],
                is_active=True
            )
            template.thumbnail.save(file_name, ContentFile(thumb_bytes), save=False)
            template.preview_image.save(file_name, ContentFile(thumb_bytes), save=False)
            template.save()
            created_templates.append(template)
        else:
            # Update thumbnail and config if missing or needs refresh
            template.config = config
            template.category = item["category"]
            template.subcategory = item["subcategory"]
            template.tags = item["tags"]
            template.is_public = True
            template.is_recommended = True
            template.is_featured = True
            template.status = DesignTemplate.Status.PUBLISHED
            if not template.thumbnail or not os.path.exists(template.thumbnail.path):
                template.thumbnail.save(file_name, ContentFile(thumb_bytes), save=False)
                template.preview_image.save(file_name, ContentFile(thumb_bytes), save=False)
            template.save()
            created_templates.append(template)

    return created_templates


class Command(BaseCommand):
    help = "Seed professional JaisTech AI Marketing Studio templates with real rendered thumbnails"

    def handle(self, *args, **options):
        if not BrandKit.objects.exists():
            BrandKit.objects.create(
                name="Default Brand Kit",
                primary_color="#2563EB",
                secondary_color="#10B981",
                font_family="Inter",
                is_default=True,
            )
            self.stdout.write(self.style.SUCCESS("Seeded Default BrandKit"))

        seeded = seed_starter_templates()
        self.stdout.write(self.style.SUCCESS(f"Successfully seeded/verified {len(seeded)} starter templates with real thumbnails."))
