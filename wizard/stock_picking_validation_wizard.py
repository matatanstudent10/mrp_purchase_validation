# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class MrpPurchaseValidacionWizard(models.TransientModel):
    _name = 'mrp.purchase.validacion.wizard'
    _description = 'Wizard para Validación de MRP Purchase con Firmas Digitales'
    
    purchase_validation_id = fields.Many2one(
        'mrp.purchase.validation', 
        'Validación MRP', 
        required=True, 
        readonly=True
    )
    
    # Campos de firmas digitales
    firma_almacen = fields.Binary(
        'Firma Almacén',
        help="Firma digital de la persona de almacén que recibe los productos"
    )
    
    firma_laboratorio = fields.Binary(
        'Firma Laboratorio',
        help="Firma digital de la persona de laboratorio que valida los productos"
    )
    
    # Boolean para determinar qué paso estamos realizando
    es_confirmacion = fields.Boolean(
        'Es Confirmación',
        default=True,
        help="True = confirmar (solo firma almacén), False = validar (solo firma laboratorio)"
    )
    
    # Boolean para determinar si es cancelación
    es_cancelacion = fields.Boolean(
        'Es Cancelación',
        default=False,
        help="True = cancelar validación con firma de responsable"
    )
    
    # Campos de nombres
    nombre_almacen = fields.Char(
        'Nombre Almacén',
        placeholder="Nombre completo de quien recibe en almacén"
    )
    
    nombre_laboratorio = fields.Char(
        'Nombre Laboratorio',
        placeholder="Nombre completo de quien valida en laboratorio"
    )
    
    # Campos para cancelación
    firma_cancelacion = fields.Binary(
        'Firma Responsable',
        help="Firma digital del responsable que cancela"
    )
    
    nombre_cancelacion = fields.Char(
        'Nombre Responsable',
        placeholder="Nombre completo del responsable que cancela"
    )
    
    motivo_cancelacion = fields.Text(
        'Motivo de Cancelación',
        placeholder="Explique el motivo de la cancelación"
    )
    
    # Campos de validación de laboratorio
    lab_material_complies = fields.Selection([
        ('yes', 'Sí'),
        ('no', 'No')
    ], string='Material cumple cantidad y descripción')
    lab_material_notes = fields.Text('Observaciones cantidad/descripción')
    
    lab_good_condition = fields.Selection([
        ('yes', 'Sí'),
        ('no', 'No')
    ], string='Buen estado')
    lab_condition_notes = fields.Text('Observaciones estado')
    
    lab_expiration_complies = fields.Selection([
        ('yes', 'Sí'),
        ('no', 'No')
    ], string='Fecha de vencimiento')
    lab_expiration_date = fields.Date('Fecha de vencimiento')
    
    lab_observations = fields.Text('Observaciones de laboratorio')
    
    # Información para mostrar
    referencia = fields.Char(
        related='purchase_validation_id.reference', 
        string='Referencia',
        readonly=True
    )
    
    proveedor = fields.Char(
        related='purchase_validation_id.provider_id.name',
        string='Proveedor',
        readonly=True
    )
    
    def action_confirmar_validacion(self):
        """Confirmar (paso 1: solo firma almacén)"""
        for wizard in self:
            if wizard.es_confirmacion:
                # Validar firma de almacén
                if not wizard.firma_almacen or not wizard.nombre_almacen:
                    raise ValidationError(_('La firma y nombre de almacén son requeridos para confirmar.'))
                
                # Crear attachment para firma de almacén
                attachment_almacen = self.env['ir.attachment'].create({
                    'name': f'Firma_Almacen_{wizard.purchase_validation_id.reference}',
                    'type': 'binary',
                    'datas': wizard.firma_almacen,
                    'res_model': 'mrp.purchase.validation',
                    'res_id': wizard.purchase_validation_id.id,
                    'mimetype': 'image/png',
                })

                # Mensaje de tracking para confirmación
                tracking_message = _(
                    "✅ <b>Confirmado por Almacén</b><br/>"
                    "👤 <b>Almacén:</b> %s<br/>"
                    "<img src='/web/content/%s' style='max-width:200px; max-height:100px; border:1px solid #ddd; margin:5px;'/><br/>"
                    "📅 <b>Fecha:</b> %s"
                ) % (
                    wizard.nombre_almacen,
                    attachment_almacen.id,
                    fields.Datetime.context_timestamp(wizard, fields.Datetime.now()).strftime('%d/%m/%Y %H:%M')
                )
                
                # Actualizar el registro
                wizard.purchase_validation_id.write({
                    'state': 'confirmed',
                    'date_signature_warehouse': fields.Datetime.now(),
                    'nombre_almacen': wizard.nombre_almacen,
                })
                
                # Agregar mensaje al tracking/chatter
                wizard.purchase_validation_id.message_post(
                    body=tracking_message,
                    message_type='notification',
                    subtype_xmlid='mail.mt_note'
                )
                
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('¡Confirmado!'),
                        'message': _('El registro ha sido confirmado por almacén. Ahora puede proceder a validar con laboratorio.'),
                        'type': 'success',
                        'sticky': False,
                        'next': {
                            'type': 'ir.actions.act_window_close'
                        }
                    }
                }
    
    def action_validar_laboratorio(self):
        """Validar (paso 2: solo firma laboratorio)"""
        for wizard in self:
            # Validar firma de laboratorio
            if not wizard.firma_laboratorio or not wizard.nombre_laboratorio:
                raise ValidationError(_('La firma y nombre de laboratorio son requeridos para validar.'))
            
            # Validar que los campos de laboratorio estén completos en el wizard
            if not wizard.lab_material_complies:
                raise ValidationError(_('Debe indicar si el material cumple con cantidad/descripción'))
            if not wizard.lab_good_condition:
                raise ValidationError(_('Debe indicar si el material está en buen estado'))
            if not wizard.lab_expiration_complies:
                raise ValidationError(_('Debe indicar la fecha de vencimiento'))
            
            # Actualizar los campos en la validación de compra
            wizard.purchase_validation_id.write({
                'lab_material_complies': wizard.lab_material_complies,
                'lab_material_notes': wizard.lab_material_notes,
                'lab_good_condition': wizard.lab_good_condition,
                'lab_condition_notes': wizard.lab_condition_notes,
                'lab_expiration_complies': wizard.lab_expiration_complies,
                'lab_expiration_date': wizard.lab_expiration_date,
                'lab_observations': wizard.lab_observations,
            })
            
            # Crear attachment para firma de laboratorio
            attachment_laboratorio = self.env['ir.attachment'].create({
                'name': f'Firma_Laboratorio_{wizard.purchase_validation_id.reference}',
                'type': 'binary',
                'datas': wizard.firma_laboratorio,
                'res_model': 'mrp.purchase.validation',
                'res_id': wizard.purchase_validation_id.id,
                'mimetype': 'image/png',
            })

            # Mensaje de tracking para validación
            tracking_message = _(
                "✅ <b>Validado por Laboratorio</b><br/>"
                "🧪 <b>Laboratorio:</b> %s<br/>"
                "<img src='/web/content/%s' style='max-width:200px; max-height:100px; border:1px solid #ddd; margin:5px;'/><br/>"
                "📅 <b>Fecha:</b> %s"
            ) % (
                wizard.nombre_laboratorio,
                attachment_laboratorio.id,
                fields.Datetime.context_timestamp(wizard, fields.Datetime.now()).strftime('%d/%m/%Y %H:%M')
            )
            
            # Actualizar el registro a done
            wizard.purchase_validation_id.write({
                'state': 'done',
                'date_signature_meteorologie': fields.Datetime.now(),
                'nombre_laboratorio': wizard.nombre_laboratorio,
            })
            
            # Agregar mensaje al tracking/chatter
            wizard.purchase_validation_id.message_post(
                body=tracking_message,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
            
            # Forzar recálculo del campo mrp_validation_done en stock.picking relacionados
            purchase_order = wizard.purchase_validation_id.purchase_id
            if purchase_order:
                stock_pickings = self.env['stock.picking'].search([
                    ('origin', '=', purchase_order.name)
                ])
                # Invalidar cache para que se recalcule
                stock_pickings.invalidate_cache(['mrp_validation_done'])
                for picking in stock_pickings:
                    picking._compute_mrp_validation_done()
            
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('¡Validación Completada!'),
                'message': _('El registro ha sido completamente validado por laboratorio.'),
                'type': 'success',
                'sticky': False,
                'next': {
                    'type': 'ir.actions.act_window_close'
                }
            }
        }
    
    def action_cancelar_validacion(self):
        """Cancelar validación con firma de responsable"""
        for wizard in self:
            # Validar firma y datos de cancelación
            if not wizard.firma_cancelacion or not wizard.nombre_cancelacion or not wizard.motivo_cancelacion:
                raise ValidationError(_('La firma, nombre del responsable y motivo son requeridos para cancelar.'))
            
            # Crear attachment para firma de cancelación
            attachment_cancelacion = self.env['ir.attachment'].create({
                'name': f'Firma_Cancelacion_{wizard.purchase_validation_id.reference}',
                'type': 'binary',
                'datas': wizard.firma_cancelacion,
                'res_model': 'mrp.purchase.validation',
                'res_id': wizard.purchase_validation_id.id,
                'mimetype': 'image/png',
            })

            # Mensaje de tracking para devolución a borrador
            tracking_message = _(
                "🔄 <b>Devuelto a Borrador para Correcciones</b><br/>"
                "👤 <b>Responsable:</b> %s<br/>"
                "📝 <b>Motivo:</b> %s<br/>"
                "<img src='/web/content/%s' style='max-width:200px; max-height:100px; border:1px solid #ddd; margin:5px;'/><br/>"
                "📅 <b>Fecha:</b> %s"
            ) % (
                wizard.nombre_cancelacion,
                wizard.motivo_cancelacion,
                attachment_cancelacion.id,
                fields.Datetime.context_timestamp(wizard, fields.Datetime.now()).strftime('%d/%m/%Y %H:%M')
            )
            
            # Actualizar el registro a borrador para permitir correcciones
            wizard.purchase_validation_id.write({
                'state': 'draft',
            })
            
            # Agregar mensaje al tracking/chatter
            wizard.purchase_validation_id.message_post(
                body=tracking_message,
                message_type='notification',
                subtype_xmlid='mail.mt_note'
            )
            
            # Forzar recálculo en stock.picking relacionados
            purchase_order = wizard.purchase_validation_id.purchase_id
            if purchase_order:
                stock_pickings = self.env['stock.picking'].search([
                    ('origin', '=', purchase_order.name)
                ])
                # Invalidar cache para que se recalcule
                stock_pickings.invalidate_cache(['mrp_validation_done'])
                for picking in stock_pickings:
                    picking._compute_mrp_validation_done()
            
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Devuelto a Borrador'),
                'message': _('La validación ha sido devuelta a borrador para permitir correcciones.'),
                'type': 'success',
                'sticky': False,
                'next': {
                    'type': 'ir.actions.act_window_close'
                }
            }
        }