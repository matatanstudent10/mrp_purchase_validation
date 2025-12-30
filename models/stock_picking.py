# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class StockPicking(models.Model):
    _inherit = 'stock.picking'
    
    # Tus campos ya existentes
    is_in_mrp = fields.Boolean('Está en MRP', default=False, readonly=True, tracking=True, help="Indica si la orden de compra contiene productos MRP")
    is_validated = fields.Boolean('Validado', default=False, readonly=True, tracking=True)
    in_mrp_purchase_validation = fields.Boolean('Validación de Compra', tracking=True, compute="_compute_in_mrp_purchase_validation", help="Indica si la orden de compra contiene productos MRP")

    
    
    
    @api.depends('origin', 'picking_type_id')
    def _compute_in_mrp_purchase_validation(self):
        for record in self:
            # Solo mostrar validación para pickings de tipo incoming
            if record.picking_type_id.code != 'incoming':
                record.in_mrp_purchase_validation = False
                continue
                
            purchase_order = self.env['purchase.order'].search([
                ('name', '=', record.origin)
            ], limit=1)
            record.in_mrp_purchase_validation = purchase_order.in_mrp_purchase_validation if purchase_order else False
    
    
    
    # Campo para saber si la validación MRP está completada
    mrp_validation_done = fields.Boolean('Validación MRP Completada', compute="_compute_mrp_validation_done")
    
    # Campo para saber si hay backorders pendientes de esta OC
    mrp_backorders_pending = fields.Boolean('Backorders MRP Pendientes', compute="_compute_mrp_backorders_pending")
    
    # Enlace directo al registro de validación MRP específico de este picking
    mrp_purchase_validation_id = fields.Many2one('mrp.purchase.validation', string='Validación MRP')
    
    def _compute_mrp_validation_done(self):
        for record in self:
            # Si tiene enlace directo, usar ese registro específico
            if record.mrp_purchase_validation_id:
                record.mrp_validation_done = record.mrp_purchase_validation_id.state == 'done'
            else:
                record.mrp_validation_done = False
                
    def _compute_mrp_backorders_pending(self):
        for record in self:
            if not record.origin:
                record.mrp_backorders_pending = False
                continue
                
            # Buscar la OC relacionada
            purchase_order = self.env['purchase.order'].search([
                ('name', '=', record.origin)
            ], limit=1)
            
            if not purchase_order:
                record.mrp_backorders_pending = False
                continue
                
            # Buscar backorders pendientes (draft o confirmed) de la misma OC
            pending_validations = self.env['mrp.purchase.validation'].search([
                ('purchase_id', '=', purchase_order.id),
                ('state', 'in', ['draft', 'confirmed']),
                ('id', '!=', record.mrp_purchase_validation_id.id if record.mrp_purchase_validation_id else False)
            ])
            
            record.mrp_backorders_pending = len(pending_validations) > 0
    
    @api.model
    def create(self, vals):
        """Override create para heredar is_in_mrp de la OC y crear validación automáticamente"""
        picking = super(StockPicking, self).create(vals)
        
        # Si tiene origin (número de OC) y es de tipo incoming, verificar si es MRP
        if picking.origin and picking.picking_type_id.code == 'incoming':
            # Buscar la OC relacionada por el campo origin
            purchase_order = self.env['purchase.order'].search([
                ('name', '=', picking.origin)
            ], limit=1)
            
            if purchase_order:
                # Heredar el campo is_in_mrp de la OC
                picking.is_in_mrp = purchase_order.is_in_mrp
                # Marcar que necesita validación MRP si tiene productos MRP
                picking.in_mrp_purchase_validation = purchase_order.in_mrp_purchase_validation
                
                # Si la OC necesita validación MRP, crear automáticamente la validación
                if purchase_order.in_mrp_purchase_validation:
                    validation = self._create_mrp_purchase_validation(purchase_order, picking)
                    picking.mrp_purchase_validation_id = validation.id
                
        return picking
    
    def create_mrp_purchase_validation(self):
        """Crear validación MRP para este picking (llamado manualmente)"""
        self.ensure_one()
        
        # Solo crear validaciones para pickings de tipo incoming
        if self.picking_type_id.code != 'incoming':
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Sin validación MRP'),
                    'message': _('Solo los ingresos (IN) requieren validación MRP, no los movimientos internos.'),
                    'type': 'info',
                }
            }
        
        if self.mrp_purchase_validation_id:
            return  # Ya tiene validación
            
        # Buscar la OC relacionada
        purchase_order = self.env['purchase.order'].search([
            ('name', '=', self.origin)
        ], limit=1)
        
        if not purchase_order or not purchase_order.is_in_mrp:
            return
            
        # Crear la validación
        validation = self._create_mrp_purchase_validation(purchase_order, self)
        self.mrp_purchase_validation_id = validation.id
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Validación MRP Creada'),
                'message': _('Se ha creado la validación MRP para este picking.'),
                'type': 'success',
            }
        }
    
    def _create_mrp_purchase_validation(self, purchase_order, picking):
        """Crear registro de validación MRP con las líneas de productos MRP del stock.picking"""
        _logger.info(f"🔍 INICIANDO _create_mrp_purchase_validation")
        _logger.info(f"   Picking: {picking.name} (ID: {picking.id})")
        _logger.info(f"   Total move_lines en picking: {len(picking.move_lines)}")

        validation_vals = {
            'purchase_id': purchase_order.id,
            'provider_id': purchase_order.partner_id.id,
            'date': fields.Date.today(),
            'state': 'draft',
        }

        validation = self.env['mrp.purchase.validation'].create(validation_vals)

        # Crear líneas basadas en movimientos MRP de este picking (con conversiones ya aplicadas)
        created_lines = 0
        _logger.info(f"   Iterando move_lines del picking...")
        for move in picking.move_lines:
            _logger.info(f"   - Move: {move.product_id.name} (qty: {move.product_uom_qty})")

            # Verificar si el producto es MRP (relajar condiciones para debug)
            if (hasattr(move.product_id, 'subgrupo') and
                move.product_id.subgrupo and
                move.product_id.subgrupo.codigo == '1002'):

                _logger.info(f"     ✅ ES MRP - Creando línea de validación")
                line_vals = {
                    'purchase_validation_id': validation.id,
                    'product_id': move.product_id.id,
                    'quantity': move.product_uom_qty,  # Cantidad del picking (con conversiones aplicadas)
                    'uom_id': move.product_uom.id,    # Unidad del picking (ej: g en lugar de kg)
                    'purchase_id': purchase_order.id,
                }
                self.env['mrp.purchase.validation.line'].create(line_vals)
                created_lines += 1
            else:
                _logger.info(f"     ❌ NO ES MRP o no tiene subgrupo")

        _logger.info(f"   RESULTADO: {created_lines} líneas MRP creadas desde move_lines")

        # Si no se crearon líneas desde movimientos, usar las líneas de la OC como fallback
        if created_lines == 0:
            _logger.warning(f"   ⚠️ CAYENDO AL FALLBACK - Usando líneas de la OC")
            mrp_lines = purchase_order.order_line.filtered(
                lambda line: (hasattr(line.product_id, 'subgrupo') and
                             line.product_id.subgrupo and
                             line.product_id.subgrupo.codigo == '1002')
            )
            _logger.warning(f"   Líneas MRP en OC: {len(mrp_lines)}")

            for line in mrp_lines:
                _logger.warning(f"   - Línea OC: {line.product_id.name} (qty original: {line.product_qty})")

                # Obtener cantidad ya validada en OTRAS validaciones de la misma OC
                # para calcular solo lo RESTANTE
                existing_validations = self.env['mrp.purchase.validation'].search([
                    ('purchase_id', '=', purchase_order.id),
                    ('id', '!=', validation.id),  # Excluir la que estamos creando
                    ('state', '!=', 'cancel'),  # Excluir canceladas
                ])

                # Sumar cantidad ya validada para este producto
                already_validated_qty = sum(
                    val_line.quantity
                    for val in existing_validations
                    for val_line in val.line_ids
                    if val_line.product_id.id == line.product_id.id
                )
                _logger.warning(f"     Ya validado: {already_validated_qty}")

                # Convertir cantidad de la OC a la unidad de medida predeterminada del producto
                converted_quantity = line.product_uom._compute_quantity(
                    line.product_qty,
                    line.product_id.product_tmpl_id.uom_id,
                    rounding_method='HALF-UP'
                )
                _logger.warning(f"     Convertida de OC: {converted_quantity}")

                # Calcular cantidad RESTANTE a validar
                remaining_quantity = converted_quantity - already_validated_qty
                _logger.warning(f"     Restante a validar: {remaining_quantity}")

                # Solo crear línea si hay cantidad pendiente
                if remaining_quantity > 0.01:  # Permitir tolerancia de redondeo
                    _logger.warning(f"     ✅ Creando línea con cantidad restante: {remaining_quantity}")
                    line_vals = {
                        'purchase_validation_id': validation.id,
                        'product_id': line.product_id.id,
                        'quantity': remaining_quantity,  # ✅ Cantidad restante, no la total
                        'uom_id': line.product_id.product_tmpl_id.uom_id.id,
                        'purchase_id': purchase_order.id,
                    }
                    self.env['mrp.purchase.validation.line'].create(line_vals)
                else:
                    _logger.warning(f"     ⏭️ Saltando - no hay cantidad pendiente")

        _logger.info(f"✅ Validación creada con ID: {validation.id}")
        _logger.info(f"   Total líneas en validación: {len(validation.line_ids)}")
        return validation
    
    
    def button_validate(self):
        """Override para validar que la validación MRP esté completada y manejar backorders"""
        for picking in self:
            # Si tiene validación MRP pero no está completada, mostrar error
            if picking.in_mrp_purchase_validation and not picking.mrp_validation_done:
                raise ValidationError(_(
                    'Este recibo está vinculado a una validación MRP que debe estar completada antes de procesar.\n'
                    'Por favor, complete primero la validación MRP correspondiente.'
                ))
            
            # Validar que las cantidades coincidan entre validación y picking
            if picking.mrp_purchase_validation_id and picking.mrp_validation_done:
                picking._validate_quantities_match()
        
        # Llamar al método padre para procesar el picking
        result = super(StockPicking, self).button_validate()
        
        # Después de procesar, manejar backorders de validación MRP si es necesario
        for picking in self:
            if picking.in_mrp_purchase_validation and picking.backorder_id:
                self._handle_mrp_validation_backorder(picking)
        
        return result
    
    def _validate_quantities_match(self):
        """Validar que las cantidades del picking coincidan con la validación MRP"""
        validation = self.mrp_purchase_validation_id
        if not validation:
            return
        
        # Crear diccionario con cantidades de la validación MRP
        validation_quantities = {}
        for line in validation.line_ids:
            validation_quantities[line.product_id.id] = line.quantity
        
        # Verificar cantidades del picking (usar qty_done que es lo que realmente se recibe)
        # Solo validar productos MRP (subgrupo 1002)
        errors = []
        for move in self.move_lines:
            # Solo validar si el producto es MRP
            if not (move.product_id.subgrupo and move.product_id.subgrupo.codigo == '1002'):
                continue
                
            product_id = move.product_id.id
            # Sumar todas las qty_done de las líneas detalladas para este producto
            picking_qty = sum(move_line.qty_done for move_line in move.move_line_ids)
            
            if product_id in validation_quantities:
                validation_qty = validation_quantities[product_id]
                
                # Permitir pequeñas diferencias por redondeo (0.01)
                if abs(picking_qty - validation_qty) > 0.01:
                    errors.append(
                        _('• %s: Picking = %s %s, Validación = %s %s') % (
                            move.product_id.name,
                            picking_qty,
                            move.product_uom.name,
                            validation_qty,
                            move.product_uom.name
                        )
                    )
            else:
                errors.append(
                    _('• %s: Producto en picking pero no en validación MRP') % move.product_id.name
                )
        
        # Verificar productos MRP en validación que no están en picking
        picking_mrp_product_ids = set([
            move.product_id.id for move in self.move_lines 
            if move.product_id.subgrupo and move.product_id.subgrupo.codigo == '1002'
        ])
        for line in validation.line_ids:
            if line.product_id.id not in picking_mrp_product_ids and line.quantity > 0:
                errors.append(
                    _('• %s: Producto en validación MRP pero no en picking') % line.product_id.name
                )
        
        if errors:
            error_message = _(
                '❌ LAS CANTIDADES NO COINCIDEN ENTRE EL PICKING Y LA VALIDACIÓN MRP\n\n'
                'Diferencias encontradas:\n%s\n\n'
                '💡 Por favor, ajuste las cantidades en la validación MRP para que coincidan '
                'con las cantidades reales del picking antes de validar.'
            ) % '\n'.join(errors)
            
            raise ValidationError(error_message)
    
    def _handle_mrp_validation_backorder(self, original_picking):
        """Crear nuevo mrp.purchase.validation para el backorder"""
        _logger.info(f"🔄 MANEJO DE BACKORDER para picking original: {original_picking.name}")

        # Buscar el backorder creado más reciente
        backorder = self.env['stock.picking'].search([
            ('backorder_id', '=', original_picking.id)
        ], order='id desc', limit=1)

        _logger.info(f"   Backorder encontrado: {backorder.name if backorder else 'NINGUNO'}")

        if backorder and backorder.origin and not backorder.mrp_purchase_validation_id:
            _logger.info(f"   ✅ Backorder válido para procesar")
            _logger.info(f"   Backorder move_lines ANTES de refresh: {len(backorder.move_lines)}")
            if backorder.move_lines:
                _logger.info(f"   Productos en moves ANTES: {[m.product_id.name for m in backorder.move_lines]}")

            # ✅ Refrescar el backorder para evitar issues de cache/contexto ORM
            # Cuando Odoo crea el backorder durante button_validate(), puede haber
            # desincronización entre el recordset en sesión y los datos en BD
            _logger.info(f"   🔄 Refrescando backorder...")
            backorder = backorder.with_context({})
            backorder.invalidate_cache()

            _logger.info(f"   Backorder move_lines DESPUÉS de refresh: {len(backorder.move_lines)}")
            if backorder.move_lines:
                _logger.info(f"   Productos en moves DESPUÉS: {[m.product_id.name for m in backorder.move_lines]}")

            purchase_order = self.env['purchase.order'].search([
                ('name', '=', backorder.origin)
            ], limit=1)

            if purchase_order and purchase_order.in_mrp_purchase_validation:
                _logger.info(f"   📋 Creando validación para backorder...")
                # Crear validación específica para este backorder
                validation = self._create_mrp_purchase_validation(purchase_order, backorder)
                # Enlazar el backorder con su validación específica
                backorder.mrp_purchase_validation_id = validation.id
                _logger.info(f"   ✅ Validación de backorder creada e enlazada (ID: {validation.id})")
            else:
                _logger.warning(f"   ❌ PO no requiere validación MRP")
        else:
            _logger.warning(f"   ❌ Backorder no válido o ya tiene validación")
    
    def open_mrp_purchase_validation(self):
        """Abrir la validación MRP específica de este picking"""
        if self.mrp_purchase_validation_id:
            # Si tiene validación específica, abrirla directamente
            return {
                'name': 'Validación de Compra',
                'type': 'ir.actions.act_window',
                'res_model': 'mrp.purchase.validation',
                'view_mode': 'form',
                'res_id': self.mrp_purchase_validation_id.id,
                'target': 'current',
            }
        else:
            # Si no tiene validación, crearla automáticamente
            purchase_order = self.env['purchase.order'].search([
                ('name', '=', self.origin)
            ], limit=1)
            
            if purchase_order and purchase_order.in_mrp_purchase_validation:
                validation = self._create_mrp_purchase_validation(purchase_order, self)
                self.mrp_purchase_validation_id = validation.id
                
                return {
                    'name': 'Validación de Compra',
                    'type': 'ir.actions.act_window',
                    'res_model': 'mrp.purchase.validation',
                    'view_mode': 'form',
                    'res_id': validation.id,
                    'target': 'current',
                }
            else:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': 'Sin validación MRP',
                        'message': 'Este picking no requiere validación MRP.',
                        'type': 'info',
                    }
                }

