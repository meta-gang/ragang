import { t, useLanguage } from '../../i18n';
import React, { useEffect, useId, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import styled from 'styled-components';
import { X } from 'lucide-react';
import { socket } from '../../apis/socket';
import { runKey } from '../../utils/display';
import type { EvaluationRun } from '../../globals/types';
import { activateDialog } from './MetricDialog';
import * as S from './Dashboard.styled';

type Reply = { ok: boolean; history_key?: string; deleted?: string[]; code?: string; dependents?: string[] };

const failures: Record<string, string> = {
  not_found: '이미 지워졌거나 찾을 수 없는 기록입니다. 새로고침한 뒤 확인하세요.',
  busy: '이 흐름을 평가하는 중이라 지우지 못했습니다. 평가가 끝난 뒤 다시 시도하세요.',
  connection: '연결을 확인하고 다시 시도하세요.',
  error: '기록을 지우지 못했습니다. 저장된 기록은 그대로입니다.',
};

/**
 * Lists the saved runs with a delete button each. Nothing is deleted before the user confirms.
 *
 * @param runs Runs in chronological order.
 * @param labels Display names by run key.
 * @param onDeleted Receives the history keys that the server deleted.
 */
export function RunHistory({
  runs,
  labels,
  onDeleted,
}: {
  runs: EvaluationRun[];
  labels: Record<string, string>;
  onDeleted: (keys: string[]) => void;
}) {
  useLanguage();
  const [target, setTarget] = useState<{ key: string; label: string; requests: number } | null>(null);
  const [dependents, setDependents] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const pending = useRef<string | null>(null);
  const askedAgain = useRef(0);
  const deleted = useRef(onDeleted);
  deleted.current = onDeleted;
  useEffect(() => {
    const reply = (message: Reply) => {
      if (!pending.current || message.history_key !== pending.current) return;
      pending.current = null;
      setBusy(false);
      if (!message.ok && message.code === 'has_dependents') {
        askedAgain.current = Date.now();
        setDependents(message.dependents?.length || 1);
        return;
      }
      setTarget(null);
      setNotice(message.ok ? 'done:' + (message.deleted?.length || 1) : message.code || 'error');
      if (message.ok) deleted.current(message.deleted || []);
    };
    const connection = (message: { status: string }) => {
      if (message.status === 'connected' || !pending.current) return;
      pending.current = null;
      setBusy(false);
      setTarget(null);
      setNotice('connection');
    };
    socket.on('run-deleted', reply);
    socket.on('connection-state', connection);
    return () => {
      socket.off('run-deleted', reply);
      socket.off('connection-state', connection);
    };
  }, []);
  const saved = runs.filter((run) => run.persisted !== false);
  if (!saved.length && !notice) return null;
  const confirm = () => {
    // The second click of a double click must not confirm a question that has just changed.
    if (!target || busy || Date.now() - askedAgain.current < 600) return;
    if (socket.send({ topic: 'delete-run', history_key: target.key, cascade: dependents > 0 })) {
      pending.current = target.key;
      setBusy(true);
    } else {
      setTarget(null);
      setNotice('connection');
    }
  };
  return (
    <Panel>
      <summary>{t('저장된 평가 기록 {0}개', saved.length)}</summary>
      <ul>
        {[...saved].reverse().map((run) => {
          const label = labels[runKey(run)];
          const requests = new Set(run.modules.flatMap((m) => m.queries.map((q) => q.queryId))).size;
          return (
            <li key={runKey(run)}>
              <span>
                <strong>{label}</strong>
                {requests > 0 && <small>{t('질문 {0}건', requests)}</small>}
              </span>
              <S.IconButton
                type="button"
                aria-label={t('{0} 기록 지우기', label)}
                title={t('기록 지우기')}
                onClick={() => {
                  setNotice('');
                  setDependents(0);
                  setTarget({ key: run.timestamp, label, requests });
                }}
              >
                <X size={18} />
              </S.IconButton>
            </li>
          );
        })}
      </ul>
      {notice && (
        <p role="status">
          {notice.startsWith('done:')
            ? t('평가 기록 {0}개를 지웠습니다.', notice.slice(5))
            : t(failures[notice] ?? failures.error)}
        </p>
      )}
      {target && (
        <ConfirmDialog
          key={dependents}
          title={dependents ? t('다시 평가한 기록도 함께 지울까요?') : t('이 평가 기록을 지울까요?')}
          action={busy ? t('지우는 중…') : dependents ? t('기록 {0}개 모두 지우기', dependents + 1) : t('지우기')}
          busy={busy}
          onCancel={() => {
            if (!busy) setTarget(null);
          }}
          onConfirm={confirm}
        >
          <strong>{target.label}</strong>
          <br />
          {dependents
            ? t('이 실행의 답변으로 다시 평가한 기록이 {0}개 있습니다. 원본만 따로 지울 수 없습니다.', dependents)
            : t('이 실행의 질문, 답변, 문서와 점수를 모두 지웁니다.')}{' '}
          {t('지운 기록은 되돌릴 수 없습니다.')}
        </ConfirmDialog>
      )}
    </Panel>
  );
}

function ConfirmDialog({
  title,
  action,
  busy,
  onCancel,
  onConfirm,
  children,
}: {
  title: string;
  action: string;
  busy: boolean;
  onCancel: () => void;
  onConfirm: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const cancel = useRef(onCancel);
  const id = useId();
  cancel.current = onCancel;
  useEffect(() => (ref.current ? activateDialog(ref.current, () => cancel.current()) : undefined), []);
  const dialog = (
    <S.ModalOverlay
      onClick={(event) => {
        if (event.target === event.currentTarget) onCancel();
      }}
    >
      <Confirmation
        ref={ref}
        role="alertdialog"
        aria-modal="true"
        aria-labelledby={`${id}-title`}
        aria-describedby={`${id}-description`}
        tabIndex={-1}
      >
        <S.BoxTitle id={`${id}-title`}>{title}</S.BoxTitle>
        <p id={`${id}-description`}>{children}</p>
        <div>
          {/* The first control receives the focus, so Enter cancels. aria-disabled keeps the focus inside. */}
          <button type="button" aria-disabled={busy} onClick={onCancel}>
            {t('취소')}
          </button>
          <button type="button" className="danger" aria-disabled={busy} onClick={onConfirm}>
            {action}
          </button>
        </div>
      </Confirmation>
    </S.ModalOverlay>
  );
  return typeof document === 'undefined' ? dialog : createPortal(dialog, document.body);
}

const Panel = styled.details`
  margin: 16px 0;
  padding: 14px 18px;
  border: 1px solid var(--border);
  border-radius: 12px;
  background: var(--surface);
  color: var(--text);
  summary {
    cursor: pointer;
    font-weight: 600;
  }
  ul {
    list-style: none;
    margin: 12px 0 0;
    padding: 0;
    max-height: 340px;
    overflow-y: auto;
  }
  li {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 6px 0;
    border-top: 1px solid var(--border);
    font-size: 13px;
  }
  li span {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  small {
    margin-left: 8px;
    color: var(--muted);
  }
  > p {
    margin: 12px 0 0;
    font-size: 13px;
  }
`;

const Confirmation = styled(S.DialogPanel)`
  width: min(460px, 100%);
  p {
    margin: 0;
    font-size: 14px;
    line-height: 1.6;
    overflow-wrap: anywhere;
  }
  > div {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
  }
  button {
    min-height: 44px;
    padding: 8px 18px;
    border: 1px solid var(--control-border, #8795ad);
    border-radius: 8px;
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-weight: 600;
    cursor: pointer;
  }
  .danger {
    border-color: var(--danger, #b42318);
    background: var(--danger, #b42318);
    color: #fff;
  }
  [aria-disabled='true'] {
    opacity: 0.6;
    cursor: default;
  }
`;
