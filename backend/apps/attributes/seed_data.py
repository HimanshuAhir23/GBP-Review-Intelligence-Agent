from .models import AttributeDefinition

DEFAULT_CATEGORY_ATTRIBUTES = {
    "Restaurant / Hotel": [
        ("Food Quality", "Product", "Freshness, ingredients, and overall food standard."),
        ("Taste", "Product", "Flavor, seasoning, and culinary satisfaction.", "Food Quality"),
        ("Portion Size", "Product", "Quantity and serving size relative to expectations.", "Food Quality"),
        ("Staff Behaviour", "Service", "Politeness, attentiveness, and attitude of staff."),
        ("Hospitality", "Service", "Warmth, welcoming experience, and guest care.", "Staff Behaviour"),
        ("Ambience", "Environment", "Atmosphere, seating comfort, lighting, and music."),
        ("Cleanliness", "Hygiene", "Cleanliness of dining area, tables, kitchen visibility, and restrooms."),
        ("Pricing", "Value", "Value for money, menu prices, and billing fairness."),
        ("Delivery", "Operations", "Timeliness, packaging, and accuracy of delivery orders."),
        ("Waiting Time", "Operations", "Seating wait time and order preparation speed."),
    ],
    "Hospital / Healthcare": [
        ("Doctor Expertise", "Clinical", "Medical competence, diagnosis clarity, and doctor communication."),
        ("Treatment Quality", "Clinical", "Effectiveness and thoroughness of medical treatment.", "Doctor Expertise"),
        ("Patient Care", "Service", "Empathy, follow-up, and bedside manner.", "Treatment Quality"),
        ("Staff Behaviour", "Service", "Nursing, reception, and support staff courtesy."),
        ("Waiting Time", "Operations", "OPD, consultation, and diagnostic waiting duration."),
        ("Appointment Management", "Operations", "Scheduling ease, slot adherence, and check-in flow.", "Waiting Time"),
        ("Cleanliness", "Hygiene", "Sanitation of wards, waiting rooms, and equipment."),
        ("Facilities", "Infrastructure", "Availability and quality of medical equipment and rooms."),
        ("Billing", "Value", "Billing transparency, insurance handling, and charges."),
    ],
    "Retail / Shopping": [
        ("Product Quality", "Product", "Durability, authenticity, and condition of merchandise."),
        ("Product Availability", "Inventory", "Stock availability, sizes, and variety."),
        ("Pricing", "Value", "Price competitiveness and value for money."),
        ("Offers", "Value", "Discounts, loyalty perks, and promotional deals.", "Pricing"),
        ("Staff Assistance", "Service", "Helpfulness and product knowledge of store associates."),
        ("Customer Service", "Service", "Post-purchase support and complaint handling.", "Staff Assistance"),
        ("Billing Speed", "Operations", "Checkout speed and POS efficiency."),
        ("Store Cleanliness", "Hygiene", "Aisle neatness, lighting, and trial room hygiene."),
        ("Return Policy", "Policy", "Ease of exchanges, refunds, and warranty support."),
    ],
    "Banking / Financial Services": [
        ("Staff Behaviour", "Service", "Professionalism and courtesy of branch/relationship staff."),
        ("Customer Support", "Service", "Responsiveness of helpline, branch desk, and RM.", "Staff Behaviour"),
        ("Issue Resolution", "Service", "Effectiveness and speed in resolving disputes or errors.", "Customer Support"),
        ("Transaction Speed", "Operations", "Speed of teller, NEFT/RTGS, and counter processing."),
        ("Loan Processing", "Operations", "Documentation clarity, approval speed, and disbursement."),
        ("Digital Banking", "Technology", "Mobile app, net banking reliability, and UX."),
        ("Transparency", "Governance", "Clarity of terms, interest rates, and policies."),
        ("Charges", "Value", "Account fees, hidden charges, and penalty fairness.", "Transparency"),
    ],
    "Automobile / Service Center": [
        ("Service Quality", "Technical", "Thoroughness and reliability of vehicle servicing."),
        ("Technician Expertise", "Technical", "Diagnostic skill and mechanical competence.", "Service Quality"),
        ("Vehicle Condition", "Technical", "Post-service cleanliness, drivability, and safety.", "Service Quality"),
        ("Delivery Punctuality", "Operations", "On-time vehicle handover as promised."),
        ("Spare Parts Availability", "Inventory", "Availability of genuine parts without long backorders."),
        ("Repair Cost", "Value", "Fairness and accuracy of service estimates and invoices."),
        ("Staff Behaviour", "Service", "Service advisor politeness and communication."),
        ("Customer Support", "Service", "Status updates, follow-up, and warranty assistance.", "Staff Behaviour"),
    ],
}


def seed_default_attributes() -> int:
    """Idempotently seed default category attributes and parent-child hierarchies."""
    created_count = 0
    for category, items in DEFAULT_CATEGORY_ATTRIBUTES.items():
        name_to_obj = {}
        # First pass: create/fetch all attributes without parent link
        for item in items:
            attr_name, attr_cat, desc = item[0], item[1], item[2]
            obj, created = AttributeDefinition.objects.get_or_create(
                business_category=category,
                attribute_name=attr_name,
                business=None,
                defaults={
                    "attribute_category": attr_cat,
                    "description": desc,
                    "is_system_defined": True,
                    "is_active": True,
                },
            )
            name_to_obj[attr_name] = obj
            if created:
                created_count += 1

        # Second pass: link parent_attribute where specified
        for item in items:
            if len(item) == 4:
                attr_name, parent_name = item[0], item[3]
                obj = name_to_obj[attr_name]
                parent_obj = name_to_obj.get(parent_name)
                if parent_obj and obj.parent_attribute_id != parent_obj.id:
                    obj.parent_attribute = parent_obj
                    obj.save(update_fields=["parent_attribute"])

    return created_count
