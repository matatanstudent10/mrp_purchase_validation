# -*- coding: utf-8 -*-
# from odoo import http


# class MrpPurchaseValidation(http.Controller):
#     @http.route('/mrp_purchase_validation/mrp_purchase_validation', auth='public')
#     def index(self, **kw):
#         return "Hello, world"

#     @http.route('/mrp_purchase_validation/mrp_purchase_validation/objects', auth='public')
#     def list(self, **kw):
#         return http.request.render('mrp_purchase_validation.listing', {
#             'root': '/mrp_purchase_validation/mrp_purchase_validation',
#             'objects': http.request.env['mrp_purchase_validation.mrp_purchase_validation'].search([]),
#         })

#     @http.route('/mrp_purchase_validation/mrp_purchase_validation/objects/<model("mrp_purchase_validation.mrp_purchase_validation"):obj>', auth='public')
#     def object(self, obj, **kw):
#         return http.request.render('mrp_purchase_validation.object', {
#             'object': obj
#         })
