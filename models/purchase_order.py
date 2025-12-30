# -*- coding: utf-8 -*-
from odoo import models, api, fields, _
from odoo.exceptions import ValidationError

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'
    

    is_in_mrp = fields.Boolean('Está en MRP', default=False, readonly=True, tracking=True, help="Indica si la orden de compra contiene productos MRP")
    in_mrp_purchase_validation = fields.Boolean('Validación de Compra', default=False, readonly=True, tracking=True, help="Indica si la orden de compra contiene productos MRP")
    
    
    def action_po_ok(self):
        """se Hereda método para validar productos MRP antes de confirmar"""
        for record in self:
            record.check_mrp_products()
            # No crear mrp.purchase.validation aquí - se creará desde stock.picking
            
        return super(PurchaseOrder, self).action_po_ok()
   
    def check_mrp_products(self):
        """Verificar si la orden de compra contiene productos MRP (código subgrupo 1002)"""
        for record in self:
            has_mrp = any(
                line.product_id and
                line.product_id.subgrupo and
                line.product_id.subgrupo.codigo == '1002'
                for line in record.order_line
            )
            record.is_in_mrp = has_mrp
            record.in_mrp_purchase_validation = has_mrp  # Marcar que necesita validación
        
    def create_mrp_purchase_validation(self):
        """Crear validación de compra para productos MRP"""
        self.ensure_one()
        if not self.is_in_mrp:
            return
            
        # Verificar si ya existe una validación para esta orden de compra
        existing_validation = self.env['mrp.purchase.validation'].search([
            ('purchase_id', '=', self.id)
        ], limit=1)
        
        if existing_validation:
            return  # Ya existe, no crear duplicado
            
        # Filtrar líneas MRP una sola vez
        mrp_lines = self.order_line.filtered(
            lambda line: line.product_id.subgrupo.codigo == '1002'
        )
        if not mrp_lines:
            return
            
        # Crear validación de compra
        self.env['mrp.purchase.validation'].create({
            'provider_id': self.partner_id.id,
            'date': fields.Date.today(),
            'purchase_id': self.id,
            'line_ids': [(0, 0, {
                'product_id': line.product_id.id,
                'quantity': line.product_qty,
                'uom_id': line.product_uom.id,
                'purchase_id': self.id,
            }) for line in mrp_lines]
        })
        self.in_mrp_purchase_validation = True
        

