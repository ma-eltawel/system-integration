from odoo import models
from ..services import api_connector

class RunCron(models.Model):
    _name = 'run.cron'

    def update_system_data(self):
        api_connector.SystemApi.get_product()
        api_connector.SystemApi.get_customer()
        api_connector.SystemApi.get_order()