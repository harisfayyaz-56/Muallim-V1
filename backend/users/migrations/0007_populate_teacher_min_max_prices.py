from django.db import migrations

def populate_min_max_prices(apps, schema_editor):
    Teacher = apps.get_model('users', 'Teacher')
    for teacher in Teacher.objects.all():
        # Recalculate min_price and max_price based on subject_prices and active subjects/categories
        active_items = set()
        if teacher.categories:
            active_items.update([c.strip() for c in teacher.categories.split(',') if c.strip()])
        if teacher.subjects:
            active_items.update([s.strip() for s in teacher.subjects.split(',') if s.strip()])
        
        prices = []
        if isinstance(teacher.subject_prices, dict):
            # Clean keys
            cleaned_prices = {k.strip(): v for k, v in teacher.subject_prices.items() if v is not None}
            teacher.subject_prices = cleaned_prices
            
            for item in active_items:
                price_val = cleaned_prices.get(item)
                if price_val is not None:
                    try:
                        prices.append(float(price_val))
                    except (ValueError, TypeError):
                        pass
        
        for item in active_items:
            if not isinstance(teacher.subject_prices, dict) or item not in teacher.subject_prices:
                prices.append(float(teacher.hourly_rate))
                
        valid_prices = [p for p in prices if p > 0]
        if not valid_prices:
            valid_prices = prices if prices else [float(teacher.hourly_rate)]
            
        from decimal import Decimal
        teacher.min_price = Decimal(str(round(min(valid_prices), 2)))
        teacher.max_price = Decimal(str(round(max(valid_prices), 2)))
        teacher.save()

class Migration(migrations.Migration):

    dependencies = [
        ('users', '0006_teacher_max_price_teacher_min_price_and_more'),
    ]

    operations = [
        migrations.RunPython(populate_min_max_prices),
    ]
