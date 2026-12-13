import React, { useSyncExternalStore } from 'react';
import styled from 'styled-components';
import { Info } from 'lucide-react';
import { useLanguage } from '../i18n';
import { getJudgeNotice, subscribeJudgeNotice } from '../utils/judge';

const Notice = styled.p`
  && {
    display: flex;
    align-items: flex-start;
    gap: 7px;
    margin: 8px 0 0;
    padding: 9px 12px;
    border-radius: 8px;
    font-size: 13px;
    line-height: 1.55;
    color: var(--text);
    background: var(--surface-soft);
  }
  svg {
    flex-shrink: 0;
    margin-top: 3px;
    color: var(--accent);
  }
`;

/** Shown beside results that a model judged. It informs only; no confirmation step is required. */
export function JudgeNotice() {
  const locale = useLanguage();
  const notice = useSyncExternalStore(subscribeJudgeNotice, getJudgeNotice, getJudgeNotice);
  return (
    <Notice role="note">
      <Info size={15} aria-hidden="true" />
      <span>{notice[locale] ?? notice.en}</span>
    </Notice>
  );
}
