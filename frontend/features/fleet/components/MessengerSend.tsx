import { useEffect, useState } from 'react';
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
  const [cooldown, setCooldown] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [dialogAnchorPoint, setDialogAnchorPoint] = useState<{
    x: number;
    y: number;
  } | null>(null);
  const [feedback, setFeedback] = useState<{
    kind: 'success' | 'error';
    message: string;
  } | null>(null);
  const [errorTooltipOpen, setErrorTooltipOpen] = useState(false);

  useEffect(() => {
    if (!cooldown) return;

    const timer = window.setTimeout(() => {
      setCooldown(false);
      setFeedback(null);
    }, 3 * 60 * 1000);

    return () => window.clearTimeout(timer);
  }, [cooldown]);

  const sendToBale = async () => {
    if (sending || cooldown) return;

    setSending(true);
    setFeedback(null);
    setErrorTooltipOpen(false);

    try {
      const result = await client.post(
        '/api/notifications/send-vehicle-problems',
        { vehicle_id: vehicleId }
      );

      if (!isMessengerResponse(result)) {
        throw new Error('پاسخ سرور برای ارسال پیام معتبر نیست.');
      }

      if (result.sent) {
        setFeedback({
          kind: 'success',
          message: result.message,
        });
        setCooldown(true);
      } else {
        setFeedback({
          kind: 'error',
          message: result.message || 'پیام به بله ارسال نشد.',
        });
        setErrorTooltipOpen(true);
      }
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
      setErrorTooltipOpen(true);
    } finally {
      setSending(false);
      setConfirmOpen(false);
    }
  };

  const buttonState = sending
    ? 'messenger-send__button--sending'
    : cooldown
      ? 'messenger-send__button--success'
      : feedback?.kind === 'error'
        ? 'messenger-send__button--error'
        : '';

  return (
    <div className="messenger-send">
      <div className="messenger-send__action">
        <button
          type="button"
          className={`messenger-send__button ${buttonState}`}
          onClick={(event) => {
            if (sending || cooldown) return;

            setDialogAnchorPoint(
              event.detail === 0
                ? null
                : { x: event.clientX, y: event.clientY }
            );
            setConfirmOpen(true);
          }}
          disabled={sending || cooldown}
          aria-label={
            cooldown
              ? `پیام خودروی ${vehicleName} ارسال شده است`
              : `ارسال مشکلات خودروی ${vehicleName} به بله`
          }
          aria-describedby={
            feedback?.kind === 'error' && errorTooltipOpen
              ? `messenger-error-${vehicleId}`
              : undefined
          }
        >
          <span aria-hidden="true">
            {cooldown ? '✓' : feedback?.kind === 'error' ? '!' : '➤'}
          </span>
          {sending
            ? 'در حال ارسال...'
            : cooldown
              ? 'ارسال شد'
              : feedback?.kind === 'error'
                ? 'ارسال ناموفق'
                : 'ارسال به بله'}
        </button>

        {feedback?.kind === 'error' && errorTooltipOpen && (
          <div
            id={`messenger-error-${vehicleId}`}
            className="messenger-send__tooltip"
            role="alert"
          >
            <span>{feedback.message}</span>
            <button
              type="button"
              className="messenger-send__tooltip-close"
              onClick={() => setErrorTooltipOpen(false)}
              aria-label="بستن پیام خطا"
              title="بستن"
            >
              ×
            </button>
          </div>
        )}
      </div>

      <ConfirmDialog
        open={confirmOpen}
        placement="click"
        anchorPoint={dialogAnchorPoint ?? undefined}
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
