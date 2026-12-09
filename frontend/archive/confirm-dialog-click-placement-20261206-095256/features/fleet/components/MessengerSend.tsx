import { useState } from 'react';
import type { ApiClient } from '../../../shared/types/api-client';
import { ConfirmDialog } from '../../../shared/components/ConfirmDialog';

interface MessengerResponse {
  success: boolean;
  sent: boolean;
  problem_count?: number;
  message: string;
}

interface MessengerSendProps {
  client: ApiClient;
  vehicleId: string;
  vehicleName: string;
}

function isMessengerResponse(value: unknown): value is MessengerResponse {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    return false;
  }

  const response = value as Record<string, unknown>;

  return (
    response.success === true &&
    typeof response.sent === 'boolean' &&
    typeof response.message === 'string'
  );
}

export function MessengerSend({
  client,
  vehicleId,
  vehicleName,
}: MessengerSendProps) {
  const [sending, setSending] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [feedback, setFeedback] = useState<{
    kind: 'success' | 'info' | 'error';
    message: string;
  } | null>(null);

  const sendToBale = async () => {
    if (sending) return;

    setSending(true);
    setFeedback(null);

    try {
      const result = await client.post(
        '/api/notifications/send-vehicle-problems',
        { vehicle_id: vehicleId }
      );

      if (!isMessengerResponse(result)) {
        throw new Error('پاسخ سرور برای ارسال پیام معتبر نیست.');
      }

      setFeedback({
        kind: result.sent ? 'success' : 'info',
        message: result.message,
      });
    } catch (error) {
      let message = error instanceof Error
        ? error.message
        : 'ارسال پیام با خطا مواجه شد.';

      if (message.includes('Authenticated actions are available only through Zabbix')) {
        message = 'ارسال واقعی فقط در محیط ماژول Zabbix و پس از احراز هویت امکان‌پذیر است.';
      } else if (message.includes('Unable to send vehicle notification')) {
        message = 'ارسال پیام به بله ناموفق بود. تنظیمات و وضعیت سرویس را بررسی کنید.';
      }

      setFeedback({ kind: 'error', message });
    } finally {
      setSending(false);
      setConfirmOpen(false);
    }
  };

  return (
    <div className="messenger-send">
      <button
        type="button"
        className="messenger-send__button"
        onClick={() => setConfirmOpen(true)}
        disabled={sending}
        aria-label={`ارسال مشکلات خودروی ${vehicleName} به بله`}
      >
        <span aria-hidden="true">➤</span>
        {sending ? 'در حال ارسال...' : 'ارسال به بله'}
      </button>

      {feedback && (
        <span
          className={`messenger-send__feedback messenger-send__feedback--${feedback.kind}`}
          role="status"
          aria-live="polite"
        >
          {feedback.message}
        </span>
      )}

      <ConfirmDialog
        open={confirmOpen}
        title="ارسال پیام به بله"
        description={`مشکلات فعال خودروی ${vehicleName} با شناسه ${vehicleId} ارسال شود؟`}
        details="پیام فقط برای همین خودرو ارسال خواهد شد."
        confirmLabel="ارسال پیام"
        tone="primary"
        busy={sending}
        onConfirm={sendToBale}
        onCancel={() => {
          if (!sending) setConfirmOpen(false);
        }}
      />
    </div>
  );
}
