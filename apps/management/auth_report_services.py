# apps/management/auth_report_services.py
"""
Authority Report Service - PURE FIXED LEVY SYSTEM
Role-Based Report Access (P004)
"""

import io
import csv
from datetime import datetime
from io import BytesIO
from django.utils import timezone
from django.db.models import Sum, Count, Q

# ReportLab for PDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

from apps.core.models import TraderProfile, AuthorityProfile
from apps.trading.models import Payment


class AuthReportService:
    """Authority Report Service with Role-Based Access Control (P004)"""
    
    PRIMARY_COLOR = '#1A5F7A'
    
    # ============================================
    # PERMISSION CHECKS
    # ============================================
    
    @staticmethod
    def can_generate_revenue_report(staff):
        if not staff.has_permission('P004'):
            return False
        return True
    
    @staticmethod
    def can_generate_compliance_report(staff):
        if not staff.has_permission('P004'):
            return False
        return True
    
    @staticmethod
    def can_generate_trader_report(staff):
        if not staff.has_permission('P004'):
            return False
        return True
    
    @staticmethod
    def get_available_reports(staff):
        reports = []
        if staff.has_permission('P004'):
            reports.append({
                'id': 'revenue',
                'name': 'Revenue Report',
                'description': 'Revenue breakdown by date, category, and zone',
                'icon': 'FiBarChart2',
                'available_formats': ['pdf', 'excel', 'csv', 'json']
            })
            reports.append({
                'id': 'compliance',
                'name': 'Compliance Report',
                'description': 'Trader compliance rates and statistics',
                'icon': 'FiUsers',
                'available_formats': ['pdf', 'excel', 'csv', 'json']
            })
            reports.append({
                'id': 'trader',
                'name': 'Trader Report',
                'description': 'Detailed trader information and history',
                'icon': 'FiUser',
                'available_formats': ['pdf', 'excel', 'csv', 'json']
            })
        return reports
    
    # ============================================
    # REVENUE REPORT - FIXED WITH business_id
    # ============================================
    
    @staticmethod
    def generate_revenue_report(start_date, end_date, authority, zone=None, category=None, business_id=None):
        """Generate Revenue Report with optional business_id filter"""
        
        try:
            # Query payments
            payments = Payment.objects.filter(
                status='completed',
                payment_for_date__gte=start_date,
                payment_for_date__lte=end_date
            )
            
            # Apply zone filter
            if zone:
                payments = payments.filter(trader__assigned_zone=zone)
            elif authority.assigned_zone and not authority.has_permission('P018'):
                payments = payments.filter(trader__assigned_zone=authority.assigned_zone)
            
            # Apply category filter
            if category:
                payments = payments.filter(trader__category=category)
            
            # ✅ NEW: Apply business_id filter
            if business_id:
                payments = payments.filter(business_id=business_id)
            
            # Calculate metrics
            total_revenue = payments.aggregate(total=Sum('amount'))['total'] or 0
            total_transactions = payments.count()
            total_traders = payments.values('trader').distinct().count()
            
            # Daily breakdown
            daily_breakdown = payments.values('payment_for_date').annotate(
                total=Sum('amount'),
                count=Count('id')
            ).order_by('payment_for_date')
            
            # Category breakdown
            category_breakdown = payments.values('trader__category').annotate(
                total=Sum('amount'),
                count=Count('id')
            ).order_by('trader__category')
            
            return {
                'report_type': 'revenue',
                'generated_at': timezone.now().isoformat(),
                'generated_by': authority.full_name,
                'role': authority.role_title,
                'period': {
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat(),
                    'total_days': (end_date - start_date).days + 1
                },
                'filters': {
                    'zone': zone or authority.assigned_zone,
                    'category': category,
                    'business_id': business_id  # ✅ NEW: Include in filters
                },
                'summary': {
                    'total_revenue': float(total_revenue),
                    'total_transactions': total_transactions,
                    'total_traders': total_traders,
                    'average_transaction': float(total_revenue / total_transactions) if total_transactions > 0 else 0,
                    'average_per_day': float(total_revenue / ((end_date - start_date).days + 1))
                },
                'daily_breakdown': list(daily_breakdown),
                'category_breakdown': list(category_breakdown)
            }
        except Exception as e:
            return {
                'report_type': 'revenue',
                'error': str(e),
                'generated_at': timezone.now().isoformat(),
                'generated_by': authority.full_name,
                'role': authority.role_title,
                'period': {
                    'start_date': start_date.isoformat(),
                    'end_date': end_date.isoformat(),
                    'total_days': (end_date - start_date).days + 1
                },
                'filters': {
                    'zone': zone or authority.assigned_zone,
                    'category': category,
                    'business_id': business_id  # ✅ NEW
                },
                'summary': {
                    'total_revenue': 0,
                    'total_transactions': 0,
                    'total_traders': 0,
                    'average_transaction': 0,
                    'average_per_day': 0
                },
                'daily_breakdown': [],
                'category_breakdown': []
            }
    
    # ============================================
    # COMPLIANCE REPORT
    # ============================================
    
    @staticmethod
    def generate_compliance_report(month, year, authority, zone=None):
        """Generate Compliance Report"""
        
        try:
            # Get traders
            traders = TraderProfile.objects.filter(status='active')
            
            if zone:
                traders = traders.filter(assigned_zone=zone)
            elif authority.assigned_zone and not authority.has_permission('P018'):
                traders = traders.filter(assigned_zone=authority.assigned_zone)
            
            total_traders = traders.count()
            
            # Get paid traders
            paid_payments = Payment.objects.filter(
                status='completed',
                payment_for_date__year=year,
                payment_for_date__month=month
            )
            
            if zone:
                paid_payments = paid_payments.filter(trader__assigned_zone=zone)
            elif authority.assigned_zone and not authority.has_permission('P018'):
                paid_payments = paid_payments.filter(trader__assigned_zone=authority.assigned_zone)
            
            paid_trader_ids = paid_payments.values_list('trader_id', flat=True).distinct()
            paid_count = len(paid_trader_ids)
            
            # Calculate compliance
            compliance_rate = (paid_count / total_traders * 100) if total_traders > 0 else 0
            total_revenue = paid_payments.aggregate(total=Sum('amount'))['total'] or 0
            
            # Category compliance
            category_compliance = []
            for cat in ['A', 'B', 'C']:
                cat_traders = traders.filter(category=cat)
                cat_total = cat_traders.count()
                cat_paid = paid_payments.filter(trader__category=cat).values('trader').distinct().count()
                category_compliance.append({
                    'category': cat,
                    'total_traders': cat_total,
                    'paid_traders': cat_paid,
                    'compliance_rate': (cat_paid / cat_total * 100) if cat_total > 0 else 0
                })
            
            return {
                'report_type': 'compliance',
                'generated_at': timezone.now().isoformat(),
                'generated_by': authority.full_name,
                'role': authority.role_title,
                'period': {
                    'month': month,
                    'year': year,
                    'month_name': datetime(year, month, 1).strftime('%B %Y')
                },
                'filters': {
                    'zone': zone or authority.assigned_zone
                },
                'summary': {
                    'total_traders': total_traders,
                    'paid_traders': paid_count,
                    'non_compliant_traders': total_traders - paid_count,
                    'compliance_rate': round(compliance_rate, 2),
                    'total_revenue': float(total_revenue),
                    'average_per_trader': float(total_revenue / paid_count) if paid_count > 0 else 0
                },
                'category_compliance': category_compliance
            }
        except Exception as e:
            return {
                'report_type': 'compliance',
                'error': str(e),
                'generated_at': timezone.now().isoformat(),
                'generated_by': authority.full_name,
                'role': authority.role_title,
                'period': {
                    'month': month,
                    'year': year,
                    'month_name': datetime(year, month, 1).strftime('%B %Y')
                },
                'filters': {
                    'zone': zone or authority.assigned_zone
                },
                'summary': {
                    'total_traders': 0,
                    'paid_traders': 0,
                    'non_compliant_traders': 0,
                    'compliance_rate': 0,
                    'total_revenue': 0,
                    'average_per_trader': 0
                },
                'category_compliance': []
            }
    
    # ============================================
    # TRADER REPORT
    # ============================================
    
    @staticmethod
    def generate_trader_report(authority, zone=None, status=None):
        """Generate Trader Report"""
        
        try:
            traders = TraderProfile.objects.select_related('user')
            
            if zone:
                traders = traders.filter(assigned_zone=zone)
            elif authority.assigned_zone and not authority.has_permission('P018'):
                traders = traders.filter(assigned_zone=authority.assigned_zone)
            
            if status:
                traders = traders.filter(status=status)
            
            trader_data = []
            for trader in traders[:100]:
                payments = Payment.objects.filter(trader=trader, status='completed')
                total_paid = payments.aggregate(total=Sum('amount'))['total'] or 0
                total_days = payments.count()
                
                trader_data.append({
                    'trader_id': trader.trader_id_code,
                    'full_name': trader.user.full_name,
                    'phone_number': trader.user.phone_number,
                    'email': trader.user.email,
                    'category': trader.category,
                    'business_type': trader.get_business_type_display(),
                    'assigned_zone': trader.assigned_zone,
                    'status': trader.status,
                    'registration_date': trader.registration_date.isoformat() if trader.registration_date else None,
                    'total_paid': float(total_paid),
                    'total_days_paid': total_days,
                })
            
            total_traders = len(trader_data)
            active_traders = sum(1 for t in trader_data if t['status'] == 'active')
            suspended_traders = sum(1 for t in trader_data if t['status'] == 'suspended')
            inactive_traders = sum(1 for t in trader_data if t['status'] == 'inactive')
            
            return {
                'report_type': 'trader',
                'generated_at': timezone.now().isoformat(),
                'generated_by': authority.full_name,
                'role': authority.role_title,
                'filters': {
                    'zone': zone or authority.assigned_zone,
                    'status': status
                },
                'summary': {
                    'total_traders': total_traders,
                    'active_traders': active_traders,
                    'suspended_traders': suspended_traders,
                    'inactive_traders': inactive_traders,
                    'by_category': {
                        'A': sum(1 for t in trader_data if t['category'] == 'A'),
                        'B': sum(1 for t in trader_data if t['category'] == 'B'),
                        'C': sum(1 for t in trader_data if t['category'] == 'C')
                    }
                },
                'traders': trader_data
            }
        except Exception as e:
            return {
                'report_type': 'trader',
                'error': str(e),
                'generated_at': timezone.now().isoformat(),
                'generated_by': authority.full_name,
                'role': authority.role_title,
                'filters': {
                    'zone': zone or authority.assigned_zone,
                    'status': status
                },
                'summary': {
                    'total_traders': 0,
                    'active_traders': 0,
                    'suspended_traders': 0,
                    'inactive_traders': 0,
                    'by_category': {'A': 0, 'B': 0, 'C': 0}
                },
                'traders': []
            }
    
    # ============================================
    # PDF GENERATION - MATCHES WORKING AdminReportService
    # ============================================
    
    @staticmethod
    def export_to_pdf(report_data):
        """Export report as PDF - Returns bytes (matching working pattern)"""
        buffer = BytesIO()
        report_type = report_data.get('report_type', 'report')
        
        # Create PDF document - using the exact same pattern as working example
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            topMargin=2*cm,
            bottomMargin=2*cm,
            leftMargin=2.5*cm,
            rightMargin=2.5*cm,
            title=f"DMS {report_type.title()} Report"
        )
        
        styles = getSampleStyleSheet()
        
        # Custom styles - matching working example
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=22,
            textColor=colors.HexColor('#1A5F7A'),
            alignment=TA_CENTER,
            spaceAfter=20,
            fontName='Helvetica-Bold'
        )
        
        subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=styles['Normal'],
            fontSize=12,
            textColor=colors.HexColor('#666666'),
            alignment=TA_CENTER,
            spaceAfter=30
        )
        
        section_title_style = ParagraphStyle(
            'SectionTitle',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#1A5F7A'),
            spaceBefore=20,
            spaceAfter=12,
            fontName='Helvetica-Bold'
        )
        
        body_style = ParagraphStyle(
            'Body',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#333333'),
            alignment=TA_LEFT,
            spaceAfter=8
        )
        
        story = []
        
        # ============================================
        # HEADER
        # ============================================
        story.append(Paragraph("DIGITAL MICRO-LEVY SYSTEM", title_style))
        story.append(Paragraph("(DMS)", title_style))
        story.append(Spacer(1, 5))
        story.append(Paragraph(f"{report_type.upper()} REPORT", subtitle_style))
        
        # ============================================
        # METADATA
        # ============================================
        metadata_data = []
        
        if report_type == 'revenue':
            period = report_data.get('period', {})
            start_date = period.get('start_date', '')
            end_date = period.get('end_date', '')
            if start_date and end_date:
                try:
                    if isinstance(start_date, str):
                        start_display = datetime.fromisoformat(start_date[:10]).strftime('%d %B %Y')
                    else:
                        start_display = start_date.strftime('%d %B %Y')
                except:
                    start_display = str(start_date)
                try:
                    if isinstance(end_date, str):
                        end_display = datetime.fromisoformat(end_date[:10]).strftime('%d %B %Y')
                    else:
                        end_display = end_date.strftime('%d %B %Y')
                except:
                    end_display = str(end_date)
                metadata_data.append(["Period:", f"{start_display} to {end_display}"])
        elif report_type == 'compliance':
            period = report_data.get('period', {})
            month_name = period.get('month_name', '')
            if month_name:
                metadata_data.append(["Period:", month_name])
        
        metadata_data.append(["Generated By:", report_data.get('generated_by', 'N/A')])
        metadata_data.append(["Role:", report_data.get('role', 'N/A')])
        metadata_data.append(["Generated On:", timezone.now().strftime("%d %B %Y, %H:%M:%S")])
        
        filters = report_data.get('filters', {})
        if filters.get('zone'):
            metadata_data.append(["Zone:", filters['zone']])
        if filters.get('category'):
            metadata_data.append(["Category:", filters['category']])
        if filters.get('business_id'):  # ✅ NEW: Show business_id in metadata
            metadata_data.append(["Business ID:", filters['business_id']])
        
        # Create metadata table - using working example style
        metadata_table = Table(metadata_data, colWidths=[5*cm, 10*cm])
        metadata_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#666666')),
            ('TEXTCOLOR', (1, 0), (1, -1), colors.HexColor('#333333')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
        ]))
        story.append(metadata_table)
        story.append(Spacer(1, 20))
        
        # ============================================
        # EXECUTIVE SUMMARY
        # ============================================
        story.append(Paragraph("1. EXECUTIVE SUMMARY", section_title_style))
        
        summary = report_data.get('summary', {})
        
        if report_type == 'revenue':
            summary_text = f"""
            This report provides a comprehensive revenue summary for the period.
            Total revenue collected: <b>{AuthReportService._format_currency(summary.get('total_revenue', 0))}</b>
            Total transactions: <b>{summary.get('total_transactions', 0):,}</b>
            Total traders: <b>{summary.get('total_traders', 0):,}</b>
            """
        elif report_type == 'compliance':
            period = report_data.get('period', {})
            month_name = period.get('month_name', '')
            summary_text = f"""
            This report provides a compliance summary for {month_name}.
            Total traders: <b>{summary.get('total_traders', 0):,}</b>
            Compliant traders: <b>{summary.get('paid_traders', 0):,}</b>
            Non-compliant traders: <b>{summary.get('non_compliant_traders', 0):,}</b>
            Compliance rate: <b>{summary.get('compliance_rate', 0)}%</b>
            """
        else:
            by_category = summary.get('by_category', {})
            category_text = ""
            for cat, count in by_category.items():
                category_text += f"Category {cat}: {count} traders, "
            
            summary_text = f"""
            This report provides a detailed trader summary.
            Total traders: <b>{summary.get('total_traders', 0):,}</b>
            Active traders: <b>{summary.get('active_traders', 0):,}</b>
            Suspended traders: <b>{summary.get('suspended_traders', 0):,}</b>
            Inactive traders: <b>{summary.get('inactive_traders', 0):,}</b>
            Category breakdown: {category_text}
            """
        
        story.append(Paragraph(summary_text, body_style))
        story.append(Spacer(1, 15))
        
        # ============================================
        # DETAILED BREAKDOWN
        # ============================================
        
        if report_type == 'revenue':
            story.append(Paragraph("2. REVENUE BY CATEGORY", section_title_style))
            
            category_breakdown = report_data.get('category_breakdown', [])
            if category_breakdown:
                cat_data = [["Category", "Amount", "Transactions"]]
                for item in category_breakdown:
                    cat = item.get('trader__category', 'Unknown')
                    amount = float(item.get('total', 0))
                    count = item.get('count', 0)
                    cat_data.append([
                        f"Category {cat}",
                        AuthReportService._format_currency(amount),
                        str(count)
                    ])
                
                cat_table = Table(cat_data, colWidths=[4*cm, 5*cm, 4*cm])
                cat_table.setStyle(TableStyle([
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1A5F7A')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')]),
                ]))
                story.append(cat_table)
                story.append(Spacer(1, 15))
            
            story.append(Paragraph("3. DAILY BREAKDOWN", section_title_style))
            
            daily_breakdown = report_data.get('daily_breakdown', [])
            if daily_breakdown:
                daily_data = [["Date", "Amount", "Transactions"]]
                for item in daily_breakdown:
                    date_val = item.get('payment_for_date') or item.get('date')
                    if date_val:
                        if isinstance(date_val, str):
                            try:
                                date_display = datetime.fromisoformat(date_val[:10]).strftime('%d %B %Y')
                            except:
                                date_display = date_val
                        else:
                            date_display = date_val.strftime('%d %B %Y')
                    else:
                        date_display = 'Unknown'
                    daily_data.append([
                        date_display,
                        AuthReportService._format_currency(item.get('total', 0)),
                        str(item.get('count', 0))
                    ])
                
                daily_table = Table(daily_data, colWidths=[5*cm, 5*cm, 4*cm])
                daily_table.setStyle(TableStyle([
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1A5F7A')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')]),
                ]))
                story.append(daily_table)
        
        elif report_type == 'compliance':
            story.append(Paragraph("2. COMPLIANCE BY CATEGORY", section_title_style))
            
            category_compliance = report_data.get('category_compliance', [])
            if category_compliance:
                comp_data = [["Category", "Total Traders", "Compliant", "Rate"]]
                for item in category_compliance:
                    comp_data.append([
                        f"Category {item['category']}",
                        str(item['total_traders']),
                        str(item['paid_traders']),
                        f"{item['compliance_rate']:.1f}%"
                    ])
                
                comp_table = Table(comp_data, colWidths=[4*cm, 4*cm, 4*cm, 3*cm])
                comp_table.setStyle(TableStyle([
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1A5F7A')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')]),
                ]))
                story.append(comp_table)
        
        else:  # trader
            traders = report_data.get('traders', [])
            if traders:
                story.append(Paragraph("2. TRADER LIST", section_title_style))
                trader_data = [["ID", "Name", "Category", "Zone", "Status", "Total Paid"]]
                for trader in traders[:30]:
                    trader_data.append([
                        trader.get('trader_id', '')[:12],
                        trader.get('full_name', '')[:20],
                        trader.get('category', ''),
                        trader.get('assigned_zone', ''),
                        trader.get('status', ''),
                        AuthReportService._format_currency(trader.get('total_paid', 0))
                    ])
                
                if len(traders) > 30:
                    trader_data.append(['', f'... and {len(traders) - 30} more traders', '', '', '', ''])
                
                trader_table = Table(trader_data, colWidths=[2.5*cm, 4*cm, 2*cm, 2.5*cm, 2*cm, 3.5*cm])
                trader_table.setStyle(TableStyle([
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1A5F7A')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CCCCCC')),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')]),
                ]))
                story.append(trader_table)
        
        # ============================================
        # FOOTER
        # ============================================
        story.append(Spacer(1, 20))
        story.append(Paragraph("<hr/>", styles['Normal']))
        footer_text = f"<font size=8 color='#999999'>DMS {report_type.title()} Report | Generated on {timezone.now().strftime('%d %B %Y, %H:%M:%S')} | Confidential</font>"
        story.append(Paragraph(footer_text, styles['Normal']))
        
        # ✅ BUILD PDF
        doc.build(story)
        
        # ✅ Return raw bytes (MATCHES WORKING EXAMPLE)
        pdf_value = buffer.getvalue()
        buffer.close()
        
        return pdf_value
    
    # ============================================
    # EXCEL EXPORT
    # ============================================
    
    @staticmethod
    def export_to_excel(report_data):
        """Export report as Excel - Returns BytesIO"""
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            from openpyxl.utils import get_column_letter
        except ImportError:
            raise ImportError("openpyxl is not installed. Please run: pip install openpyxl")
        
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Report"
        
        report_type = report_data.get('report_type', 'report')
        summary = report_data.get('summary', {})
        
        # Header
        ws['A1'] = f"DMS {report_type.title()} Report"
        ws['A1'].font = Font(name='Arial', size=16, bold=True, color='1A5F7A')
        ws.merge_cells('A1:F1')
        ws['A1'].alignment = Alignment(horizontal='center')
        
        row = 3
        
        # Metadata
        metadata = []
        if report_type == 'revenue':
            period = report_data.get('period', {})
            start_date = period.get('start_date', '')
            end_date = period.get('end_date', '')
            if start_date and end_date:
                try:
                    start_display = datetime.fromisoformat(start_date[:10]).strftime('%d %B %Y') if isinstance(start_date, str) else start_date.strftime('%d %B %Y')
                    end_display = datetime.fromisoformat(end_date[:10]).strftime('%d %B %Y') if isinstance(end_date, str) else end_date.strftime('%d %B %Y')
                    metadata.append(['Period:', f"{start_display} to {end_display}"])
                except:
                    pass
        elif report_type == 'compliance':
            period = report_data.get('period', {})
            month_name = period.get('month_name', '')
            if month_name:
                metadata.append(['Period:', month_name])
        
        metadata.append(['Generated By:', report_data.get('generated_by', 'N/A')])
        metadata.append(['Role:', report_data.get('role', 'N/A')])
        metadata.append(['Generated On:', datetime.now().strftime('%d %B %Y, %H:%M:%S')])
        
        filters = report_data.get('filters', {})
        if filters.get('zone'):
            metadata.append(['Zone:', filters['zone']])
        if filters.get('category'):
            metadata.append(['Category:', filters['category']])
        if filters.get('business_id'):  # ✅ NEW
            metadata.append(['Business ID:', filters['business_id']])
        
        for label, value in metadata:
            ws[f'A{row}'] = label
            ws[f'A{row}'].font = Font(name='Arial', size=10, bold=True, color='666666')
            ws[f'B{row}'] = value
            ws[f'B{row}'].font = Font(name='Arial', size=10, color='212121')
            row += 1
        
        row += 1
        
        # Summary
        ws[f'A{row}'] = "EXECUTIVE SUMMARY"
        ws[f'A{row}'].font = Font(name='Arial', size=14, bold=True, color='1A5F7A')
        row += 1
        
        summary_items = []
        if report_type == 'revenue':
            summary_items = [
                ('Total Revenue', summary.get('total_revenue', 0)),
                ('Total Transactions', summary.get('total_transactions', 0)),
                ('Total Traders', summary.get('total_traders', 0)),
            ]
        elif report_type == 'compliance':
            summary_items = [
                ('Total Traders', summary.get('total_traders', 0)),
                ('Compliant Traders', summary.get('paid_traders', 0)),
                ('Compliance Rate', f"{summary.get('compliance_rate', 0)}%"),
                ('Total Revenue', summary.get('total_revenue', 0)),
            ]
        else:
            summary_items = [
                ('Total Traders', summary.get('total_traders', 0)),
                ('Active Traders', summary.get('active_traders', 0)),
                ('Suspended Traders', summary.get('suspended_traders', 0)),
                ('Inactive Traders', summary.get('inactive_traders', 0)),
            ]
            by_category = summary.get('by_category', {})
            for cat, count in by_category.items():
                summary_items.append((f'Category {cat}', count))
        
        for label, value in summary_items:
            ws[f'A{row}'] = label
            ws[f'A{row}'].font = Font(name='Arial', size=10, bold=True)
            if 'Revenue' in label:
                ws[f'B{row}'] = AuthReportService._format_currency(value)
            else:
                ws[f'B{row}'] = value
            ws[f'B{row}'].font = Font(name='Arial', size=10, color='1A5F7A')
            row += 1
        
        row += 1
        
        # Category Breakdown
        if report_type == 'revenue':
            category_breakdown = report_data.get('category_breakdown', [])
            if category_breakdown:
                ws[f'A{row}'] = "REVENUE BY CATEGORY"
                ws[f'A{row}'].font = Font(name='Arial', size=12, bold=True, color='1A5F7A')
                row += 1
                
                headers = ['Category', 'Amount', 'Transactions']
                for col, header in enumerate(headers, 1):
                    cell = ws.cell(row=row, column=col, value=header)
                    cell.font = Font(name='Arial', size=10, bold=True, color='FFFFFF')
                    cell.fill = PatternFill(start_color='1A5F7A', end_color='1A5F7A', fill_type='solid')
                    cell.alignment = Alignment(horizontal='center')
                row += 1
                
                for item in category_breakdown:
                    cat = item.get('trader__category', 'Unknown')
                    amount = float(item.get('total', 0))
                    count = item.get('count', 0)
                    
                    ws.cell(row=row, column=1, value=f"Category {cat}")
                    ws.cell(row=row, column=2, value=amount)
                    ws.cell(row=row, column=2, number_format='#,##0.00')
                    ws.cell(row=row, column=3, value=count)
                    row += 1
        
        # Auto-fit columns
        for col in range(1, 7):
            column_letter = get_column_letter(col)
            max_length = 0
            for row_idx in range(1, ws.max_row + 1):
                cell_value = ws.cell(row=row_idx, column=col).value
                if cell_value:
                    max_length = max(max_length, len(str(cell_value)))
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
        
        buffer = BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        return buffer
    
    # ============================================
    # CSV EXPORT
    # ============================================
    
    @staticmethod
    def export_to_csv(report_data):
        """Export report as CSV - Returns string"""
        output = io.StringIO()
        writer = csv.writer(output)
        
        report_type = report_data.get('report_type', 'report')
        summary = report_data.get('summary', {})
        
        # Header
        writer.writerow([f"DMS {report_type.title()} Report"])
        writer.writerow([])
        
        # Metadata
        writer.writerow(['Generated By:', report_data.get('generated_by', 'N/A')])
        writer.writerow(['Role:', report_data.get('role', 'N/A')])
        writer.writerow(['Generated On:', datetime.now().strftime('%d %B %Y, %H:%M:%S')])
        
        if report_type == 'revenue':
            period = report_data.get('period', {})
            start_date = period.get('start_date', '')
            end_date = period.get('end_date', '')
            if start_date and end_date:
                try:
                    start_display = datetime.fromisoformat(start_date[:10]).strftime('%d %B %Y') if isinstance(start_date, str) else start_date.strftime('%d %B %Y')
                    end_display = datetime.fromisoformat(end_date[:10]).strftime('%d %B %Y') if isinstance(end_date, str) else end_date.strftime('%d %B %Y')
                    writer.writerow(['Period:', f"{start_display} to {end_display}"])
                except:
                    pass
        elif report_type == 'compliance':
            period = report_data.get('period', {})
            month_name = period.get('month_name', '')
            if month_name:
                writer.writerow(['Period:', month_name])
        
        filters = report_data.get('filters', {})
        if filters.get('zone'):
            writer.writerow(['Zone:', filters['zone']])
        if filters.get('category'):
            writer.writerow(['Category:', filters['category']])
        if filters.get('business_id'):  # ✅ NEW
            writer.writerow(['Business ID:', filters['business_id']])
        
        writer.writerow([])
        
        # Summary
        writer.writerow(['SUMMARY'])
        if report_type == 'revenue':
            writer.writerow(['Total Revenue', summary.get('total_revenue', 0)])
            writer.writerow(['Total Transactions', summary.get('total_transactions', 0)])
            writer.writerow(['Total Traders', summary.get('total_traders', 0)])
        elif report_type == 'compliance':
            writer.writerow(['Total Traders', summary.get('total_traders', 0)])
            writer.writerow(['Compliant Traders', summary.get('paid_traders', 0)])
            writer.writerow(['Compliance Rate', f"{summary.get('compliance_rate', 0)}%"])
            writer.writerow(['Total Revenue', summary.get('total_revenue', 0)])
        else:
            writer.writerow(['Total Traders', summary.get('total_traders', 0)])
            writer.writerow(['Active Traders', summary.get('active_traders', 0)])
            writer.writerow(['Suspended Traders', summary.get('suspended_traders', 0)])
            writer.writerow(['Inactive Traders', summary.get('inactive_traders', 0)])
            by_category = summary.get('by_category', {})
            for cat, count in by_category.items():
                writer.writerow([f'Category {cat}', count])
        
        writer.writerow([])
        
        # Detailed Breakdown
        if report_type == 'revenue':
            category_breakdown = report_data.get('category_breakdown', [])
            if category_breakdown:
                writer.writerow(['REVENUE BY CATEGORY'])
                writer.writerow(['Category', 'Amount', 'Transactions'])
                for item in category_breakdown:
                    cat = item.get('trader__category', 'Unknown')
                    amount = float(item.get('total', 0))
                    count = item.get('count', 0)
                    writer.writerow([f"Category {cat}", amount, count])
                writer.writerow([])
            
            daily_breakdown = report_data.get('daily_breakdown', [])
            if daily_breakdown:
                writer.writerow(['DAILY BREAKDOWN'])
                writer.writerow(['Date', 'Amount', 'Transactions'])
                for item in daily_breakdown:
                    date_val = item.get('payment_for_date') or item.get('date')
                    if date_val:
                        if isinstance(date_val, str):
                            try:
                                date_display = datetime.fromisoformat(date_val[:10]).strftime('%d %B %Y')
                            except:
                                date_display = date_val
                        else:
                            date_display = date_val.strftime('%d %B %Y')
                    else:
                        date_display = 'Unknown'
                    writer.writerow([date_display, item.get('total', 0), item.get('count', 0)])
        
        elif report_type == 'compliance':
            category_compliance = report_data.get('category_compliance', [])
            if category_compliance:
                writer.writerow(['COMPLIANCE BY CATEGORY'])
                writer.writerow(['Category', 'Total Traders', 'Compliant', 'Rate'])
                for item in category_compliance:
                    writer.writerow([
                        f"Category {item['category']}",
                        item['total_traders'],
                        item['paid_traders'],
                        f"{item['compliance_rate']:.1f}%"
                    ])
        
        else:
            traders = report_data.get('traders', [])
            if traders:
                writer.writerow(['TRADER LIST'])
                writer.writerow(['ID', 'Name', 'Category', 'Zone', 'Status', 'Total Paid'])
                for trader in traders:
                    writer.writerow([
                        trader.get('trader_id', ''),
                        trader.get('full_name', ''),
                        trader.get('category', ''),
                        trader.get('assigned_zone', ''),
                        trader.get('status', ''),
                        trader.get('total_paid', 0)
                    ])
        
        return output.getvalue()
    
    # ============================================
    # HELPERS
    # ============================================
    
    @staticmethod
    def _format_currency(amount):
        if not amount:
            return '0 TZS'
        return f"{int(amount):,} TZS"