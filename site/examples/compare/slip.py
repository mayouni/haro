class Order:
    def __init__(self, client, quantity):
        self.client = client
        self.quantity = quantity

order = Order("ada", 3)
order.quantty = 30
print(order.client, "gets", order.quantity)
