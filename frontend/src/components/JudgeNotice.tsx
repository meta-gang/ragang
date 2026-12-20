import React, { useSyncExternalStore } from 'react';
import styled from 'styled-components';
import { Info } from 'lucide-react';
import { localized, t, useLanguage } from '../i18n';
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

/**
 * Shown beside results that a model judged. It informs only; no confirmation step is required.
 *
 * @param props.models Names of the models that judged the results, as far as they were recorded.
 */
export function JudgeNotice({ models = [] }: { models?: (string | undefined)[] }) {
  const locale = useLanguage();
  const notice = useSyncExternalStore(subscribeJudgeNotice, getJudgeNotice, getJudgeNotice);
  const names = Array.from(new Set(models.filter(Boolean)));
  return (
    <Notice role="note">
      <Info size={15} aria-hidden="true" />
      <span>
        {localized({ en: notice.en ?? '', ko: notice.ko ?? '', ...notice })}
        {!!names.length && (
          <>
            {' '}
            {t('판정 모델:')} <strong>{names.join(', ')}</strong>
          </>
        )}
      </span>
    </Notice>
  );
}
