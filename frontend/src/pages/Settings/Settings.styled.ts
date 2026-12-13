import styled from 'styled-components';

export const SettingsContainer = styled.div`
  max-width: 940px;
  margin: 0 auto;
  color: var(--text);
`;
export const Header = styled.header`
  margin-bottom: 24px;
  > span {
    color: var(--accent);
    font-size: 12px;
    font-weight: 750;
    letter-spacing: 0.08em;
  }
  h1 {
    margin: 6px 0 10px;
    font-size: clamp(24px, 2.2vw, 30px);
    letter-spacing: -0.035em;
  }
  p {
    font-size: 14px;
    color: var(--muted);
    line-height: 1.8;
    max-width: 700px;
  }
`;
export const Steps = styled.ol`
  list-style: none;
  padding: 20px 24px;
  margin: 0 0 24px;
  display: flex;
  gap: 16px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  li {
    display: flex;
    gap: 10px;
    align-items: center;
    flex: 1;
    min-width: 0;
    font-size: 13px;
    color: var(--muted);
  }
  b {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    flex-shrink: 0;
    border-radius: 50%;
    background: var(--surface-soft);
    font-size: 12px;
  }
  li[aria-current='step'] {
    color: var(--accent);
    font-weight: 700;
  }
  li[aria-current='step'] b {
    background: var(--accent);
    color: white;
  }
  @media (max-width: 540px) {
    padding: 16px;
    gap: 12px;
    li {
      flex-direction: column;
      align-items: flex-start;
      font-size: 11px;
      gap: 6px;
    }
  }
`;
export const FormContainer = styled.section`
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 28px;
  @media (max-width: 640px) {
    padding: 20px;
  }
`;
export const Title = styled.h2`
  font-size: 18px;
  font-weight: 750;
  letter-spacing: -0.02em;
  margin: 0 0 8px;
`;
export const Description = styled.p`
  color: var(--muted);
  font-size: 13px;
  line-height: 1.8;
  margin: 0 0 24px;
`;
export const Fieldset = styled.fieldset`
  border: 0;
  padding: 0;
  margin: 0;
  min-width: 0;
  legend {
    margin-bottom: 14px;
    color: var(--muted);
    font-size: 12px;
    font-weight: 700;
  }
`;
export const Grid = styled.div`
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
  @media (max-width: 640px) {
    grid-template-columns: 1fr;
  }
`;
export const OptionBox = styled.label<{ $selected: boolean }>`
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 20px;
  border-radius: 12px;
  cursor: pointer;
  border: 1.5px solid ${(p) => (p.$selected ? 'var(--accent)' : 'var(--control-border)')};
  background: ${(p) => (p.$selected ? 'var(--accent-soft)' : 'var(--surface)')};
  input {
    accent-color: var(--accent);
    margin: 3px 0 0;
    flex-shrink: 0;
  }
  strong {
    font-size: 14px;
    font-weight: 700;
    display: block;
    line-height: 1.5;
    margin-bottom: 7px;
  }
  small {
    font-size: 12px;
    color: var(--muted);
    line-height: 1.8;
    display: block;
  }
  &:focus-within {
    outline: 3px solid #4f46e530;
    outline-offset: 2px;
  }
`;
export const Note = styled.p`
  background: var(--surface-soft);
  color: var(--muted);
  font-size: 12px;
  line-height: 1.8;
  border-radius: 10px;
  padding: 14px 16px;
  margin: 22px 0 0;
  overflow-wrap: anywhere;
`;
export const ListHeader = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
  font-size: 12px;
  color: var(--muted);
`;
export const FileListContainer = styled.div`
  display: flex;
  flex-direction: column;
  gap: 10px;
  max-height: 380px;
  overflow-y: auto;
  padding: 3px;
`;
export const FileToggleItem = styled.label<{ $selected: boolean }>`
  display: flex;
  align-items: center;
  gap: 12px;
  border: 1.5px solid ${(p) => (p.$selected ? 'var(--accent)' : 'var(--control-border)')};
  background: ${(p) => (p.$selected ? 'var(--accent-soft)' : 'var(--surface)')};
  border-radius: 10px;
  padding: 15px;
  cursor: pointer;
  input {
    accent-color: var(--accent);
    flex-shrink: 0;
  }
  svg {
    color: var(--accent);
    flex-shrink: 0;
  }
  span {
    overflow-wrap: anywhere;
    font-size: 13px;
    font-weight: 600;
    min-width: 0;
  }
  small {
    margin-left: auto;
    flex-shrink: 0;
    font-size: 11px;
    color: var(--accent);
  }
  &:focus-within {
    outline: 3px solid #4f46e530;
    outline-offset: 2px;
  }
`;
export const Empty = styled.div`
  text-align: center;
  background: var(--surface-soft);
  border: 1px dashed var(--border);
  border-radius: 12px;
  padding: 32px 20px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.8;
  svg {
    color: var(--muted);
    margin-bottom: 10px;
  }
  strong {
    color: var(--text);
    display: block;
    margin-bottom: 6px;
  }
`;
export const Alert = styled.div`
  border: 1px solid #f1c8cf;
  border-radius: 10px;
  color: var(--danger);
  background: var(--danger-soft);
  padding: 14px 16px;
  font-size: 13px;
  line-height: 1.7;
  margin-bottom: 18px;
`;
export const ButtonWrapper = styled.div`
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding-top: 22px;
  margin-top: 24px;
  border-top: 1px solid var(--border);
  @media (max-width: 540px) {
    flex-direction: column-reverse;
    align-items: stretch;
  }
`;
const Button = styled.button`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border-radius: 9px;
  padding: 12px 18px;
  cursor: pointer;
  font-weight: 650;
  font-size: 13px;
  &:focus-visible {
    outline: 3px solid #4f46e540;
    outline-offset: 3px;
  }
`;
export const SubmitButton = styled(Button)`
  color: #fff;
  background: var(--accent);
  border: 1px solid var(--accent);
  &:hover {
    background: #4338ca;
  }
  &:disabled {
    color: var(--muted);
    border-color: var(--border);
    background: var(--surface-soft);
    cursor: not-allowed;
  }
`;
export const BackButton = styled(Button)`
  color: var(--muted);
  background: var(--surface);
  border: 1px solid var(--control-border);
  &:hover {
    background: var(--surface-soft);
  }
`;
export const RefreshButton = styled.button`
  border: 0;
  background: transparent;
  color: var(--accent);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  font-size: 12px;
  padding: 6px;
`;
export const RunSummary = styled.div`
  font-size: 12px;
  color: var(--muted);
  min-width: 0;
  strong {
    color: var(--text);
    display: block;
    overflow-wrap: anywhere;
    margin-bottom: 3px;
  }
`;
export const ProgressTrack = styled.div`
  height: 8px;
  background: var(--surface-soft);
  border-radius: 8px;
  overflow: hidden;
  margin: 24px 0 12px;
  > div {
    height: 100%;
    background: var(--accent);
    border-radius: 8px;
    transition: width 0.25s;
  }
  @keyframes batch-pending {
    from {
      transform: translateX(-100%);
    }
    to {
      transform: translateX(400%);
    }
  }
  &[data-pending='true'] > div {
    width: 25% !important;
    animation: batch-pending 1.4s infinite ease-in-out;
  }
  @media (prefers-reduced-motion: reduce) {
    &[data-pending='true'] > div {
      animation: none;
    }
  }
`;
export const ProgressInfo = styled.div`
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 12px;
  color: var(--muted);
  span:first-child {
    overflow-wrap: anywhere;
  }
  strong {
    color: var(--text);
    white-space: nowrap;
  }
`;
