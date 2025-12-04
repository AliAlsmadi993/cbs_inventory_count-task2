# -*- coding: utf-8 -*-
from odoo import models, fields, api, _

class InventoryCountLine(models.Model):
    _name = "inventory.count.line"
    _description = "Inventory Count Line"

    session_id = fields.Many2one("inventory.count.session", required=True, ondelete="cascade")
    product_id = fields.Many2one("product.product", required=True)
    product_category_id = fields.Many2one(related="product_id.categ_id", string="Category", store=True)
    location_id = fields.Many2one("stock.location", required=True)
    lot_id = fields.Many2one("stock.lot", string="Lot/Serial")
    package_id = fields.Many2one("stock.quant.package", string="Package")
    uom_id = fields.Many2one(related="product_id.uom_id", string="UoM")

    qty_system = fields.Float(string="System Qty", readonly=True)
    qty_counted = fields.Float(string="Counted Qty")
    
    # Req 10: Review Counted Qty
    qty_review_counted = fields.Float(string="Review Counted Qty")

    qty_delta = fields.Float(string="Delta", compute="_compute_delta", store=True)

    # Req 12, 13, 14: Calculations
    product_value_before = fields.Float(string="Value Before", compute="_compute_values", store=True) 
    count_net_difference_value = fields.Float(string="Net Diff Value", compute="_compute_values", store=True)
    variant_percentage_value = fields.Float(string="Var % Value", compute="_compute_values", store=True)
    
    # Req 11: KPI (Related to Category field added in Session file)
    accepted_product_diff_kpi = fields.Float(
        related="product_category_id.accepted_diff_kpi_percent",
        string="KPI Allowed %",
        readonly=True
    )

    # Audit info
    barcode_scanned = fields.Char(string="Scanned Barcode")
    scanned_by = fields.Many2one("res.users", string="Scanned By", default=lambda self: self.env.user)
    scanned_at = fields.Datetime(string="Scanned At", default=fields.Datetime.now)
    note = fields.Char(string="Note")
    state = fields.Selection(related="session_id.state")

    @api.depends('qty_system', 'qty_counted', 'qty_review_counted', 'state')
    def _compute_delta(self):
        for line in self:
            if line.state in ['review', 'approval', 'done', 'rejected'] and line.qty_review_counted:
                line.qty_delta = line.qty_review_counted - line.qty_system
            else:
                line.qty_delta = line.qty_counted - line.qty_system

                
    @api.depends('qty_delta', 'qty_system', 'product_id.standard_price')
    def _compute_values(self):
        for line in self:
            cost = line.product_id.standard_price or 0.0
            
            # 1. قيمة المنتج قبل الجرد
            line.product_value_before = line.qty_system * cost
            
            # 2. صافي فرق القيمة
            line.count_net_difference_value = line.qty_delta * cost
            
            # 3. نسبة الفرق في الكمية (التصحيح هنا ↓↓↓)
            if line.qty_system and line.qty_system != 0:
                # حساب الفرق المطلق في الكمية مقسوم على الكمية في النظام
                diff = abs(line.qty_delta)
                line.variant_percentage_value = (diff / abs(line.qty_system)) * 100.0
            else:
                # إذا الكمية في النظام = 0
                if line.qty_counted > 0 or line.qty_review_counted > 0:
                    # عدينا شي مش موجود في النظام → 100%
                    line.variant_percentage_value = 100.0
                else:
                    # ما في شي → 0%
                    line.variant_percentage_value = 0.0