import styled from 'styled-components';

export const PageHeader = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  margin-bottom: 24px;
  h1 {
    font-size: clamp(24px, 2.2vw, 30px);
    letter-spacing: -0.035em;
    margin: 6px 0 10px;
    color: var(--text);
  }
  p {
    color: var(--muted);
    font-size: 14px;
    line-height: 1.7;
    max-width: 760px;
  }
  @media (max-width: 640px) {
    flex-direction: column;
  }
`;
export const Eyebrow = styled.span`
  color: var(--accent);
  font-size: 12px;
  font-weight: 750;
  letter-spacing: 0.08em;
`;
export const SelectionBar = styled.div`
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  align-items: center;
  padding: 16px 20px;
  margin-bottom: 20px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  label {
    color: var(--muted);
    font-size: 12px;
    font-weight: 650;
    display: flex;
    flex-direction: column;
    gap: 6px;
    min-width: 0;
    flex: 1;
  }
  select {
    color: var(--text);
    font-size: 14px;
    border: 1px solid var(--control-border);
    background: var(--surface);
    padding: 10px 12px;
    border-radius: 8px;
    width: 100%;
    max-width: 650px;
    text-overflow: ellipsis;
  }
  @media (max-width: 640px) {
    > label {
      width: 100%;
      flex: 0 0 100%;
    }
    select {
      min-width: 0;
    }
  }
`;
export const Stats = styled.div`
  display: flex;
  gap: 20px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--muted);
  strong {
    color: var(--text);
    font-size: 20px;
    display: block;
    margin-bottom: 4px;
  }
  @media (max-width: 640px) {
    width: 100%;
    flex: 0 0 100%;
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
    > div {
      min-width: 0;
      overflow-wrap: anywhere;
    }
  }
`;
export const Alert = styled.p`
  border: 1px solid #f1c8cf;
  background: var(--danger-soft);
  color: var(--danger);
  padding: 14px 18px;
  border-radius: 10px;
  margin: 0 0 18px;
  font-size: 14px;
`;
export const PageLayout = styled.div`
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 20px;
  @media (min-width: 1100px) {
    grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
  }
`;
export const Panel = styled.section`
  background: var(--surface);
  padding: 22px;
  border-radius: 16px;
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  min-width: 0;
  overflow: hidden;
  @media (max-width: 640px) {
    padding: 16px;
  }
`;
export const FlowPanel = styled(Panel)<{ $expanded?: boolean }>`
  grid-column: 1 / -1;
  ${(p) =>
    p.$expanded
      ? 'position: relative; width: 100%; height: 100%; min-height: 0; box-sizing: border-box; overflow: auto;'
      : ''}
  .react-flow__controls {
    box-shadow: 0 3px 14px #11111116;
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
  }
  .react-flow__controls-button {
    background: white;
    color: var(--text);
    border-color: var(--border);
  }
  .react-flow__controls-button svg {
    fill: var(--text);
  }
  .react-flow__edge-text {
    fill: var(--muted);
  }
`;
export const GraphOverlay = styled.div`
  position: fixed;
  inset: 0;
  z-index: 90;
  padding: 16px;
  box-sizing: border-box;
  background: rgba(17, 17, 17, 0.35);
  display: flex;
  @media (max-width: 640px) {
    padding: 8px;
  }
`;
export const GraphCanvas = styled.div<{ $expanded?: boolean }>`
  height: ${(p) => (p.$expanded ? 'auto' : '560px')};
  min-height: ${(p) => (p.$expanded ? '180px' : '320px')};
  flex: ${(p) => (p.$expanded ? '1 1 0' : '0 0 auto')};
  background: #fafafa;
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
  margin-top: 16px;
  @media (max-width: 640px) {
    height: ${(p) => (p.$expanded ? 'auto' : '440px')};
  }
`;
export const TestQueryHeader = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 12px;
  flex-shrink: 0;
`;
export const Title = styled.h2`
  color: var(--text);
  font-size: 17px;
  font-weight: 750;
  letter-spacing: -0.025em;
  margin: 0 0 8px;
`;
export const Description = styled.p`
  color: var(--muted);
  font-size: 12px;
  line-height: 1.7;
  margin: 0 0 12px;
`;
export const ButtonGroup = styled.div`
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
`;
export const ResetButton = styled.button`
  background: var(--surface);
  color: var(--muted);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 9px 12px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  cursor: pointer;
  font-size: 12px;
  font-weight: 650;
  &:hover {
    background: var(--surface-soft);
    color: var(--text);
  }
  &:focus-visible {
    outline: 3px solid #11111140;
    outline-offset: 2px;
  }
`;
export const Legend = styled.div`
  display: flex;
  flex-wrap: wrap;
  gap: 10px 18px;
  color: var(--muted);
  font-size: 11px;
  margin-top: 12px;
  span {
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  i {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
  }
`;
export const ChatPanel = styled(Panel)`
  height: 490px;
`;
export const ResultPanel = styled(Panel)`
  max-height: 650px;
`;
export const LiveScorePanel = styled(Panel)`
  grid-column: 1 / -1;
`;
export const Empty = styled.div`
  color: var(--muted);
  background: var(--surface-soft);
  border: 1px dashed var(--border);
  padding: 28px 20px;
  border-radius: 10px;
  text-align: center;
  font-size: 13px;
  line-height: 1.8;
  margin: auto 0;
  strong {
    display: block;
    color: var(--text);
    margin-bottom: 5px;
  }
`;
export const MessageArea = styled.div`
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 14px 0 20px;
`;
export const MessageWrapper = styled.div<{ sender: 'user' | 'bot' }>`
  display: flex;
  flex-direction: column;
  align-items: ${(p) => (p.sender === 'user' ? 'flex-end' : 'flex-start')};
`;
export const MessageLabel = styled.span`
  font-size: 11px;
  color: var(--muted);
  margin: 0 4px 5px;
`;
export const MessageBubble = styled.div<{ sender: 'user' | 'bot' }>`
  max-width: 94%;
  padding: 12px 15px;
  border-radius: 12px;
  font-size: 13px;
  line-height: 1.85;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  background: ${(p) => (p.sender === 'user' ? 'var(--accent)' : 'var(--surface-soft)')};
  color: ${(p) => (p.sender === 'user' ? '#fff' : 'var(--text)')};
`;
export const InputForm = styled.form`
  display: flex;
  gap: 8px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
`;
export const StyledInput = styled.input`
  width: 100%;
  min-width: 0;
  border: 1px solid var(--control-border);
  background: var(--surface);
  color: var(--text);
  border-radius: 9px;
  padding: 11px 12px;
  font-size: 13px;
  &::placeholder {
    color: var(--muted);
  }
  &:focus {
    outline: 3px solid #11111126;
    border-color: var(--accent);
  }
`;
export const SendButton = styled.button`
  background: var(--accent);
  border: 0;
  color: #fff;
  border-radius: 9px;
  padding: 10px 15px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 650;
  flex-shrink: 0;
  &:hover {
    background: #333333;
  }
`;
export const Spinner = styled.span`
  @keyframes live-spin {
    to {
      transform: rotate(360deg);
    }
  }
  width: 12px;
  height: 12px;
  border: 2px solid #bdbdbd;
  border-top-color: var(--accent);
  border-radius: 50%;
  animation: live-spin 1s linear infinite;
  flex-shrink: 0;
`;
export const TableRow = styled.div`
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 0;
  font-size: 13px;
  color: var(--text);
  overflow-wrap: anywhere;
  span:last-child {
    font-variant-numeric: tabular-nums;
    flex-shrink: 0;
    font-weight: 650;
  }
`;
export const ModuleSection = styled.div`
  margin-bottom: 20px;
  &:last-child {
    margin: 0;
  }
`;
export const ModuleTitle = styled.h3`
  color: var(--text);
  font-size: 14px;
  margin: 0 0 12px;
`;
export const MetricsGrid = styled.div`
  display: flex;
  gap: 16px;
  overflow-x: auto;
  padding-bottom: 8px;
`;
export const MetricBox = styled.div`
  flex: 0 0 320px;
  max-width: 100%;
  min-width: 0;
`;
export const MetricTitle = styled.div`
  color: var(--muted);
  font-size: 12px;
  font-weight: 650;
  margin-bottom: 8px;
  overflow-wrap: anywhere;
`;
export const ScrollableContent = styled.div`
  max-height: 420px;
  overflow-y: auto;
  padding-right: 4px;
`;
export const Trace = styled.ol`
  list-style: none;
  padding: 0;
  margin: 12px 0 0;
  max-height: 230px;
  overflow: auto;
  li {
    display: flex;
    gap: 12px;
    align-items: baseline;
    padding: 9px 0;
    border-bottom: 1px solid var(--border);
    font-size: 12px;
  }
  b {
    color: var(--accent);
    min-width: 42px;
  }
  span {
    color: var(--text);
    overflow-wrap: anywhere;
  }
  small {
    color: var(--muted);
  }
`;
