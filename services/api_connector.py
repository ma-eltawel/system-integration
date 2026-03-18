import logging
import requests
from odoo.http import request

_logger = logging.getLogger(__name__)


def fetch_data(model, fields, domain=[]):
    url = "http://69.62.125.4:8069/jsonrpc"
    payload = {
        "jsonrpc": "2.0",
        "method": "call",
        "params": {
            "service": "object",
            "method": "execute_kw",
            "args": [
                "demo_website_com",
                28,
                "123",
                model,
                "search_read",
                [domain],
                {"fields": fields}
            ]
        },
        "id": 1
    }
    try:
        response = requests.post(url, json=payload)
        if response.status_code != 200:
            _logger.error(f"API Connection Error: Status {response.status_code}")
            return False
        data = response.json()
        if "error" in data:
            _logger.error(f"API Logic Error: {data['error']}")
            return False
        return data.get("result")
    except Exception as e:
        _logger.error(f"Exception during fetch: {str(e)}")
        return False


class SystemApi:

    @staticmethod
    def get_product():
        _logger.info("Starting Product Sync...")
        products = fetch_data(
            "product.product",
            ["name", "default_code", "list_price", "description", "categ_id"])
        if not products:
            _logger.warning("No products found!")
            return
        for p in products:
            try:
                default_code = p.get("default_code")
                if not default_code:
                    continue
                categ_id = False
                if p.get('categ_id'):
                    categ_name = p['categ_id'][1]
                    local_categ = request.env['product.category'].search([
                        ('name', '=', categ_name)
                    ], limit=1)
                    if local_categ:
                        categ_id = local_categ.id
                    else:
                        categ_id = request.env['product.category'].create({
                            'name': categ_name
                        }).id
                existing = request.env['product.product'].search([
                    ('default_code', '=', default_code)
                ], limit=1)
                vals = {
                    'default_code': default_code,
                    'name': p.get('name'),
                    'list_price': p.get('list_price'),
                    'description': p.get('description'),
                    'categ_id': categ_id
                }
                if existing:
                    existing.write(vals)
                else:
                    request.env['product.product'].create(vals)
            except Exception as e:
                _logger.error(f"Error syncing product {p.get('name')}: {str(e)}")

    @staticmethod
    def get_customer():
        _logger.info("Starting Customer Sync...")
        customers = fetch_data(
            "res.partner",
            ["name", "email", "phone", "street", "street2", "city", "zip", "state_id", "country_id", "company_name"]
        )
        if not customers:
            _logger.warning("No customers found!")
            return
        for c in customers:
            try:
                email = c.get("email")
                if not email:
                    continue
                country_id = False
                if c.get('country_id'):
                    country = request.env['res.country'].search([
                        ('name', '=', c['country_id'][1])
                    ], limit=1)
                    country_id = country.id if country else False
                state_id = False
                if c.get('state_id'):
                    state = request.env['res.country.state'].search([
                        ('name', '=', c['state_id'][1])
                    ], limit=1)
                    state_id = state.id if state else False
                existing = request.env['res.partner'].search([
                    ('email', '=', email)
                ], limit=1)
                vals = {
                    'name': c.get('name'),
                    'email': email,
                    'phone': c.get('phone'),
                    'street': c.get('street'),
                    'street2': c.get('street2'),
                    'city': c.get('city'),
                    'zip': c.get('zip'),
                    'state_id': state_id,
                    'country_id': country_id,
                    'company_name': c.get('company_name')
                }
                if existing:
                    existing.write(vals)
                else:
                    request.env['res.partner'].create(vals)
            except Exception as e:
                _logger.error(f"Error syncing customer {c.get('name')}: {str(e)}")

    @staticmethod
    def get_order():
        _logger.info("Starting Order Sync...")
        orders = fetch_data(
            "sale.order",
            ["name", "partner_id", "date_order"]
        )
        if not orders:
            _logger.warning("No orders found!")
            return
        for o in orders:
            try:
                name = o.get("name")
                partner_data = o.get("partner_id")
                if not name or not partner_data:
                    continue
                partner_name = partner_data[1]
                local_partner = request.env['res.partner'].search([
                    ('name', '=', partner_name)
                ], limit=1)
                if not local_partner:
                    local_partner = request.env['res.partner'].create({
                        'name': partner_name
                    })
                existing_order = request.env['sale.order'].search([
                    ('name', '=', name)
                ], limit=1)
                vals = {
                    'name': name,
                    'partner_id': local_partner.id,
                    'date_order': o.get('date_order'),
                }
                if existing_order:
                    existing_order.write(vals)
                    order_id = existing_order.id
                else:
                    new_order = request.env['sale.order'].create(vals)
                    order_id = new_order.id
                SystemApi.get_order_line(order_id, name)
            except Exception as e:
                _logger.error(f"Error syncing order {o.get('name')}: {str(e)}")

    @staticmethod
    def get_order_line(local_order_id, external_order_name):
        lines = fetch_data(
            "sale.order.line",
            ["order_id", "product_id", "product_uom_qty", "price_unit"]
        )
        if not lines:
            _logger.warning("No order lines found!")
            return
        for l in lines:
            try:
                if not l.get("order_id") or l["order_id"][1] != external_order_name or not l.get("product_id"):
                    continue
                product_name = l["product_id"][1]
                product = request.env['product.product'].search([
                    ('name', '=', product_name)
                ], limit=1)
                if not product:
                    _logger.warning(f"Product {product_name} not found for order line.")
                    continue
                existing_line = request.env['sale.order.line'].search([
                    ('order_id', '=', local_order_id),
                    ('product_id', '=', product.id)
                ], limit=1)
                vals = {
                    'order_id': local_order_id,
                    'product_id': product.id,
                    'name': product.name,
                    'product_uom_qty': l.get('product_uom_qty'),
                    'price_unit': l.get('price_unit')
                }
                if existing_line:
                    existing_line.write(vals)
                else:
                    request.env['sale.order.line'].create(vals)
            except Exception as e:
                _logger.error(f"Error syncing order line: {str(e)}")