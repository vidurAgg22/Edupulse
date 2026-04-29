"""core/templatetags/edupulse_tags.py – Custom template filters for EduPulse."""
from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Access dict by variable key: {{ my_dict|get_item:key }}"""
    if dictionary is None:
        return None
    return dictionary.get(key)

@register.filter
def grade_badge_color(grade):
    colors = {'O':'success','A+':'success','A':'primary',
              'B+':'info','B':'info','C':'warning','F':'danger'}
    return colors.get(grade, 'secondary')
