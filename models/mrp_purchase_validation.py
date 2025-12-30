# -*- coding: utf-8 -*-
from datetime import timedelta
from odoo import models, api, fields, _
from odoo.exceptions import ValidationError

class MrpPurchaseValidation(models.Model):
    _name = 'mrp.purchase.validation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Validación de Compras para MRP'
    _rec_name = 'reference'
    
    reference = fields.Char(string='Referencia', compute="_compute_reference", store=True)
    provider_id = fields.Many2one('res.partner', string='Proveedor')
    purchase_id = fields.Many2one('purchase.order', string='Orden de Compra')
    line_ids = fields.One2many('mrp.purchase.validation.line', 'purchase_validation_id', string='Lineas')
    date = fields.Date(string='Fecha', tracking=True)
    date_signature_meteorologie = fields.Datetime(string='Fecha Firma Meteorologia', tracking=True)
    date_signature_warehouse = fields.Datetime(string='Fecha Firma Almacen', tracking=True)
    
    # Nombres de quienes firmaron
    nombre_almacen = fields.Char(string='Nombre Almacén', tracking=True)
    nombre_laboratorio = fields.Char(string='Nombre Laboratorio', tracking=True)
    
    # Enlace inverso al picking específico
    stock_picking_id = fields.One2many('stock.picking', 'mrp_purchase_validation_id', string='Stock Picking')
    
    # Campos de validación de laboratorio
    lab_material_complies = fields.Selection([
        ('yes', 'Sí'),
        ('no', 'No')
    ], string='Material cumple cantidad y descripción', tracking=True)
    lab_material_notes = fields.Text('Observaciones cantidad/descripción')
    
    lab_good_condition = fields.Selection([
        ('yes', 'Sí'),
        ('no', 'No')
    ], string='Buen estado', tracking=True)
    lab_condition_notes = fields.Text('Observaciones estado')
    
    lab_expiration_complies = fields.Selection([
        ('yes', 'Sí'),
        ('no', 'No')
    ], string='Fecha de vencimiento', tracking=True)
    lab_expiration_date = fields.Date('Fecha de vencimiento')
    
    lab_observations = fields.Text('Observaciones de laboratorio')

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('confirmed','Confirmado'),
        ('done', 'Completado'),
        ('cancel', 'Cancelado'),
    ], string='Estado', default='draft', tracking=True)
    
    @api.depends('purchase_id', 'provider_id')
    def _compute_reference(self):
        for record in self:
            if record.purchase_id and record.provider_id:
                record.reference = record.purchase_id.name + ' - ' + record.provider_id.name
            else:
                record.reference = ''
                
    def action_confirmar(self):
        """Abrir wizard para confirmación con firma de almacén"""
        return {
            'name': _('Confirmar - Firma de Almacén'),
            'type': 'ir.actions.act_window',
            'res_model': 'mrp.purchase.validacion.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_purchase_validation_id': self.id,
                'default_es_confirmacion': True,
            }
        }
    
    def action_validar(self):
        """Abrir wizard para validación con firma de laboratorio"""
        return {
            'name': _('Validar - Firma de Laboratorio'),
            'type': 'ir.actions.act_window',
            'res_model': 'mrp.purchase.validacion.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_purchase_validation_id': self.id,
                'default_es_confirmacion': False,
            }
        }
    
    def action_cancel(self):
        """Devolver a borrador directamente sin wizard"""
        # Verificar si hay stock pickings relacionados en estado 'done'
        for picking in self.stock_picking_id:
            if picking.state == 'done':
                raise ValidationError(_("No se puede cancelar la validación porque el stock picking '%s' ya está en estado 'Realizado'.") % picking.name)
        
        # Cambiar estado directamente
        self.write({
            'state': 'cancel',
        })
        # Forzar recálculo en stock.picking relacionados  
        if self.purchase_id:
            stock_pickings = self.env['stock.picking'].search([
                ('origin', '=', self.purchase_id.name)
            ])
            # Invalidar cache para que se recalcule
            stock_pickings.invalidate_cache(['mrp_validation_done'])
            for picking in stock_pickings:
                picking._compute_mrp_validation_done()
                
    def action_draft(self):
        self.state = 'draft'
        
    
#?----------------------------------------------------------------------------------------------------------------------------------|
class MrpPurchaseValidationLine(models.Model):
    _name = 'mrp.purchase.validation.line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Validación de Compras para MRP'
    # _rec_name = 'reference'
    
    purchase_validation_id = fields.Many2one('mrp.purchase.validation', string='Validación de Compra')
    product_id = fields.Many2one('product.product', string='Producto')
    quantity = fields.Float(string='Cantidad')
    uom_id = fields.Many2one('uom.uom', string='Unidad de Medida')
    purchase_id = fields.Many2one('purchase.order', string='Orden de compra')
    
    # Backorders se crearán solo cuando se valide el stock.picking, no aquí
    
