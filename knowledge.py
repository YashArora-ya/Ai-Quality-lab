def get_warranty_months(product_id):
    warranties = {
        "demo_fan": 24,
        "demo_mixer": 12,
    }

    return warranties.get(product_id)