# -*- coding: utf-8 -*-
from odoo import models, api

class StockBackorderConfirmation(models.TransientModel):
    _inherit = "stock.backorder.confirmation"

    def process(self):
        """Override para crear mrp.purchase.validation automáticamente en backorders"""
        # Obtener los pickings originales antes de crear backorders
        original_pickings = self.pick_ids.filtered(lambda p: p.in_mrp_purchase_validation)
        
        # Llamar al método padre para crear los backorders
        result = super(StockBackorderConfirmation, self).process()
        
        # Crear validaciones MRP para los backorders generados
        for original_picking in original_pickings:
            backorders = self.env['stock.picking'].search([
                ('backorder_id', '=', original_picking.id),
                ('mrp_purchase_validation_id', '=', False)  # Solo los que no tienen validación
            ])
            
            for backorder in backorders:
                # Solo crear validaciones para backorders de tipo incoming
                if backorder.picking_type_id.code != 'incoming':
                    continue
                    
                if backorder.origin:
                    purchase_order = self.env['purchase.order'].search([
                        ('name', '=', backorder.origin)
                    ], limit=1)
                    
                    if purchase_order and purchase_order.in_mrp_purchase_validation:
                        # Crear validación específica para este backorder
                        validation = original_picking._create_mrp_purchase_validation(purchase_order, backorder)
                        # Enlazar el backorder con su validación específica
                        backorder.mrp_purchase_validation_id = validation.id
        
        return result