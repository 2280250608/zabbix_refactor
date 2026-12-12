"""
مسئولیت: تعیین وضعیت نهایی سلامت خودرو.
وظایف: اعمال اولویت رفتاری تأییدشده نسخه مبدأ.
وابستگی‌ها: کتابخانه استاندارد.
محدودیت: status_precedence تنظیم YAML در نسخه مبدأ مصرف نمی‌شد؛
بنابراین ترتیب فعلی disconnected > problem > unknown > healthy حفظ شده است.
"""


def resolve_status(router_disconnected, problems, unknowns,
                   unknown_if_no_data=True, router_unstable=False):
    if router_disconnected:
        return "disconnected"
    if router_unstable:
        return "unstable"
    if problems:
        return "problem"
    if unknowns and unknown_if_no_data:
        return "unknown"
    return "healthy"
