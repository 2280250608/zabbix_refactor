import { useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import './ConfirmDialog.css';

export type ConfirmDialogTone = 'danger' | 'primary';
export type ConfirmDialogPlacement = 'center' | 'click';

export interface ConfirmDialogAnchorPoint {
  x: number;
  y: number;
}

export interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: ReactNode;
  details?: ReactNode;
  confirmLabel?: string;
  cancelLabel?: string;
  tone?: ConfirmDialogTone;
  placement?: ConfirmDialogPlacement;
  anchorPoint?: ConfirmDialogAnchorPoint;
  busy?: boolean;
  onConfirm: () => void | Promise<void>;
  onCancel: () => void;
}

export function ConfirmDialog({
  open,
  title,
  description,
  details,
  confirmLabel = 'تأیید',
  cancelLabel = 'انصراف',
  tone = 'primary',
  placement = 'center',
  anchorPoint,
  busy = false,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const cancelButtonRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLElement>(null);
  const onCancelRef = useRef(onCancel);
  const [dialogPosition, setDialogPosition] = useState<{
    left: number;
    top: number;
  } | null>(null);

  onCancelRef.current = onCancel;

  const clickPlacement = placement === 'click' && anchorPoint !== undefined;

  useLayoutEffect(() => {
    if (!open || !clickPlacement || !anchorPoint) {
      setDialogPosition(null);
      return;
    }

    const dialog = dialogRef.current;
    if (!dialog) return;

    const rect = dialog.getBoundingClientRect();
    const margin = 16;
    const gap = 12;

    let left = anchorPoint.x + gap;
    let top = anchorPoint.y + gap;

    if (left + rect.width > window.innerWidth - margin) {
      left = anchorPoint.x - rect.width - gap;
    }

    if (top + rect.height > window.innerHeight - margin) {
      top = anchorPoint.y - rect.height - gap;
    }

    left = Math.max(
      margin,
      Math.min(left, window.innerWidth - rect.width - margin)
    );

    top = Math.max(
      margin,
      Math.min(top, window.innerHeight - rect.height - margin)
    );

    setDialogPosition({ left, top });
  }, [
    open,
    clickPlacement,
    anchorPoint?.x,
    anchorPoint?.y,
    title,
    description,
    details,
    confirmLabel,
    cancelLabel,
    tone,
  ]);

  useEffect(() => {
    if (!open) return;

    const previousFocus =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;

    cancelButtonRef.current?.focus();

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !busy) {
        event.preventDefault();
        onCancelRef.current();
      }
    };

    document.addEventListener('keydown', handleKeyDown);

    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      previousFocus?.focus();
    };
  }, [open, busy]);

  if (!open) return null;

  return createPortal(
    <div
      className={`confirm-dialog-overlay${clickPlacement ? ' confirm-dialog-overlay--click' : ''}`}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !busy) {
          onCancel();
        }
      }}
    >
      <section
        ref={dialogRef}
        className="confirm-dialog"
        style={
          clickPlacement
            ? dialogPosition
              ? {
                  left: `${dialogPosition.left}px`,
                  top: `${dialogPosition.top}px`,
                }
              : { visibility: 'hidden' }
            : undefined
        }
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="confirm-dialog-title"
        aria-describedby="confirm-dialog-description"
        dir="rtl"
      >
        <div className="confirm-dialog__icon" aria-hidden="true">
          {tone === 'danger' ? '!' : '?'}
        </div>

        <div className="confirm-dialog__content">
          <h2 id="confirm-dialog-title">{title}</h2>

          <div
            id="confirm-dialog-description"
            className="confirm-dialog__description"
          >
            {description}
          </div>

          {details && (
            <div className="confirm-dialog__details">
              {details}
            </div>
          )}
        </div>

        <div className="confirm-dialog__actions">
          <button
            ref={cancelButtonRef}
            type="button"
            className="confirm-dialog__cancel"
            onClick={onCancel}
            disabled={busy}
          >
            {cancelLabel}
          </button>

          <button
            type="button"
            className={`confirm-dialog__confirm confirm-dialog__confirm--${tone}`}
            onClick={() => void onConfirm()}
            disabled={busy}
          >
            {busy ? 'در حال انجام...' : confirmLabel}
          </button>
        </div>
      </section>
    </div>,
    document.body
  );
}
