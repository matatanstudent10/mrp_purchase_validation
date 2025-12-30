# -*- coding: utf-8 -*-
{
    'name': "MRP Purchase Validation",
    'summary': """
        Validación de productos MRP con firmas digitales en órdenes de compra
    """,
    'description': """
        Módulo que permite validar órdenes de compra que contengan productos MRP 
        mediante firmas digitales antes de procesar los ingresos de inventario.
        
        Características:
        * Detección automática de productos MRP (código subgrupo 1002)
        * Wizard de validación con firmas digitales
        * Bloqueo de validación hasta completar firmas
        * Interfaz moderna y estética
        * Tracking de firmas en el historial del recibo
    """,
    'author': "Jaime León",
    'website': "www.empaquetadurasyempaques.com",
    'license': 'AGPL-3',
    'category': 'Purchase',
    'version': '1.0.0',
    'installable': True,
    'application': True,
    'icon': '/mrp_purchase_validation/static/src/description/icono.png',
    
    # Dependencias necesarias
    'depends': [
        'base', 
        'purchase', 
        'stock',
        'web',  # Para el widget signature y notificaciones
        'mail',  # Para el tracking/chatter
        'product'  # Para acceder al campo subgrupo
    ],
    
    # Archivos de datos
    'data': [
        # Seguridad
        'security/mrp_purchase_validation_security.xml',
        'security/ir.model.access.csv',
        
        # Reportes
        'reports/mrp_purchase_validation_report.xml',
        
        # Vistas principales
        'views/stock_picking_views.xml',
        'views/mrp_purchase_validation.xml',
        
        # Wizards
        'wizard/stock_picking_validation_wizard_views.xml',
    ],
    
    # Assets web para CSS del wizard
    'assets': {
        'web.assets_backend': [
            'mrp_purchase_validation/static/src/css/signature_wizard.css',
        ],
    },
}