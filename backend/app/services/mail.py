import html
import logging
import smtplib
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import settings

logger = logging.getLogger(__name__)


class MailError(RuntimeError):
    pass


def send_mail(
    to_addr: str, subject: str, text_body: str, html_body: str | None = None
) -> None:
    if not settings.smtp_ready:
        raise MailError("未配置 SMTP")
    from_addr = settings.smtp_from or settings.smtp_username
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((settings.smtp_from_name, from_addr))
    msg["To"] = to_addr
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    timeout = settings.smtp_timeout_seconds
    if settings.smtp_ssl:
        server: smtplib.SMTP = smtplib.SMTP_SSL(
            settings.smtp_host, settings.smtp_port, timeout=timeout
        )
    else:
        server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=timeout)
    try:
        if settings.smtp_starttls and not settings.smtp_ssl:
            server.starttls()
        server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(msg)
    finally:
        try:
            server.quit()
        except Exception:  # noqa: BLE001
            pass


def render_verify_code_html(code: str, purpose_label: str) -> str:
    """验证码邮件 HTML（内联样式 + 表格布局，兼容 QQ 邮箱 / Outlook）。"""
    app_name = html.escape(settings.app_name)
    safe_code = html.escape(code)
    safe_purpose = html.escape(purpose_label)
    ttl = settings.email_code_ttl_minutes
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{safe_purpose}验证码</title>
</head>
<body style="margin:0;padding:0;background-color:#f4f6f4;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#f4f6f4;padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="width:100%;max-width:600px;background-color:#ffffff;border:1px solid #e4e9e4;border-radius:12px;overflow:hidden;">
          <tr>
            <td style="background-color:#1a7f5a;padding:22px 28px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
                <tr>
                  <td width="44" valign="middle">
                    <div style="width:40px;height:40px;border-radius:8px;background-color:#ffffff;color:#1a7f5a;font-size:14px;font-weight:700;line-height:40px;text-align:center;">高项</div>
                  </td>
                  <td valign="middle" style="padding-left:12px;">
                    <div style="font-size:17px;font-weight:700;color:#ffffff;line-height:1.4;">{app_name}</div>
                    <div style="font-size:13px;color:#cfe8dd;line-height:1.4;">邮箱验证码</div>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:28px 28px 4px 28px;">
              <div style="font-size:18px;font-weight:700;color:#1e2621;line-height:1.5;">你正在{safe_purpose}</div>
              <p style="margin:10px 0 0 0;font-size:14px;color:#4a5650;line-height:1.8;">
                请在页面中输入下面的 6 位验证码完成验证：
              </p>
            </td>
          </tr>
          <tr>
            <td style="padding:16px 28px 8px 28px;">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:#e8f2ee;border:1px solid #d1e6de;border-radius:8px;">
                <tr>
                  <td align="center" style="padding:22px 12px;font-family:Consolas,'Courier New',monospace;font-size:32px;font-weight:700;letter-spacing:8px;color:#14674a;">
                    {safe_code}
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <tr>
            <td style="padding:10px 28px 8px 28px;">
              <div style="font-size:13px;color:#7c8882;line-height:1.8;">
                验证码 {ttl} 分钟内有效，仅可使用一次。<br>
                如果这不是你本人的操作，请忽略本邮件，切勿将验证码告知他人。
              </div>
            </td>
          </tr>
          <tr>
            <td style="padding:18px 28px 26px 28px;">
              <div style="border-top:1px solid #e4e9e4;padding-top:14px;font-size:12px;color:#7c8882;line-height:1.8;">
                出于安全考虑，邮件中不会包含你的账号密码。<br>
                此邮件由系统自动发送，请勿直接回复。
              </div>
            </td>
          </tr>
        </table>
        <div style="padding-top:14px;font-size:12px;color:#9aa6a0;line-height:1.6;">{app_name} · 信息系统项目管理师（第 4 版）学习助手</div>
      </td>
    </tr>
  </table>
</body>
</html>"""


def send_verify_code_email(to_addr: str, code: str, purpose_label: str) -> None:
    """发送邮箱验证码；未配置 SMTP 或发送失败抛异常，由调用方处理。"""
    ttl = settings.email_code_ttl_minutes
    subject = f"【{settings.app_name}】{purpose_label}验证码：{code}"
    text_body = (
        f"你正在{purpose_label}，验证码：{code}\n\n"
        f"验证码 {ttl} 分钟内有效，仅可使用一次。\n"
        f"如果这不是你本人的操作，请忽略本邮件，切勿将验证码告知他人。\n\n"
        f"—— {settings.app_name}"
    )
    html_body = render_verify_code_html(code, purpose_label)
    send_mail(to_addr, subject, text_body, html_body=html_body)
