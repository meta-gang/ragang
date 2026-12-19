import styled from 'styled-components';

export const DashboardContainer = styled.div`
  display: flex;
  flex-direction: column;
  gap: 24px;
  min-width: 0;
`;

export const PageHeader = styled.header`
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
  > span {
    flex-shrink: 0;
    white-space: nowrap;
  }
  h1 {
    margin: 0 0 8px;
    color: var(--text);
    font-size: clamp(24px, 3vw, 30px);
    font-weight: 700;
    letter-spacing: -0.03em;
  }
  p {
    margin: 0;
    max-width: 720px;
    color: var(--muted);
    font-size: 14px;
    line-height: 1.7;
  }
`;

export const Eyebrow = styled.span`
  display: block;
  color: var(--accent);
  font-size: 12px;
  font-weight: 700;
  margin-bottom: 6px;
  letter-spacing: 0.04em;
`;

export const RunControls = styled.section`
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: end;
  padding: 20px;
  margin-bottom: 24px;
  border: 1px solid var(--border);
  border-radius: 16px;
  background: var(--surface);
  label {
    display: flex;
    flex-direction: column;
    gap: 7px;
    min-width: 0;
    color: var(--muted);
    font-size: 12px;
    font-weight: 600;
  }
  select {
    width: 100%;
    min-width: 0;
    min-height: 44px;
    padding: 9px 32px 9px 12px;
    border: 1px solid var(--control-border, #8a8a8a);
    border-radius: 8px;
    background: var(--surface);
    color: var(--text);
    font: inherit;
    font-size: 13px;
    font-weight: 500;
    text-overflow: ellipsis;
    &:disabled {
      color: var(--muted);
      background: var(--surface-soft);
      border-color: var(--border);
      cursor: not-allowed;
    }
  }
  @media (min-width: 1200px) {
    grid-template-columns: 1.25fr 1.25fr 0.8fr 1fr auto;
  }
  @media (max-width: 540px) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    padding: 16px;
  }
`;

export const ControlAction = styled.div`
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  span {
    font-size: 12px;
    color: var(--muted);
  }
`;

export const TextButton = styled.button`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 44px;
  padding: 8px 12px;
  border: 1px solid var(--border);
  border-radius: 8px;
  background: var(--surface);
  color: var(--text);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  text-decoration: none;
  &:hover {
    background: var(--surface-soft);
    border-color: var(--accent);
  }
`;

export const Alert = styled.div<{ $danger?: boolean }>`
  border: 1px solid var(--border);
  border-left: 3px solid ${(p) => (p.$danger ? 'var(--danger)' : 'var(--accent)')};
  border-radius: 10px;
  background: var(--surface);
  color: ${(p) => (p.$danger ? 'var(--danger)' : 'var(--text)')};
  padding: 14px 16px;
  margin-bottom: 20px;
  font-size: 14px;
  line-height: 1.6;
`;

export const RunSummary = styled.section`
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
  p {
    margin: 0;
  }
  summary {
    cursor: pointer;
    font-weight: 500;
  }
  details > div {
    padding-top: 10px;
    display: grid;
    gap: 8px;
  }
`;

export const ContextBar = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px 16px;
  flex-wrap: wrap;
  strong {
    display: block;
    color: var(--text);
    font-size: 15px;
    font-weight: 650;
  }
`;

export const RunIdentity = styled.div`
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 4px 10px;
  min-width: 0;
  > span {
    margin: 0;
    font-size: 12px;
  }
`;

export const RunDisclosureRow = styled.div`
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 0 24px;
  min-width: 0;
  > details {
    margin: 0;
    min-width: 0;
  }
  > details > summary {
    min-height: 44px;
    padding: 11px 0;
    box-sizing: border-box;
  }
  > details[open] {
    flex-basis: 100%;
  }
`;

export const Badge = styled.span<{ $tone?: 'success' | 'danger' | 'accent' }>`
  display: inline-flex;
  align-items: center;
  gap: 5px;
  width: fit-content;
  border-radius: 6px;
  padding: 4px 8px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  color: ${(p) =>
    p.$tone === 'danger' ? 'var(--danger)' : p.$tone === 'success' ? 'var(--success)' : 'var(--accent)'};
  background: ${(p) =>
    p.$tone === 'danger'
      ? 'var(--danger-soft, #fff0f2)'
      : p.$tone === 'success'
        ? 'var(--success-soft, #e9f7f3)'
        : 'var(--accent-soft, #ebebeb)'};
`;

export const Section = styled.section`
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
`;

export const SectionHeading = styled.div`
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  h2 {
    margin: 0;
    font-size: 18px;
    font-weight: 700;
    color: var(--text);
    letter-spacing: -0.02em;
  }
  p {
    margin: 5px 0 0;
    color: var(--muted);
    font-size: 13px;
    line-height: 1.6;
  }
`;

export const GridContainer = styled.div`
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
  min-width: 0;
  > * {
    min-width: 0;
  }
  @media (max-width: 1000px) {
    grid-template-columns: minmax(0, 1fr);
  }
`;

export const DistributionGrid = styled.div`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
  gap: 16px;
  min-width: 0;
`;

export const KpiCardWrapper = styled.div`
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 16px;
  min-width: 0;
  @media (max-width: 1150px) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  @media (max-width: 380px) {
    grid-template-columns: minmax(0, 1fr);
  }
`;

export const ChartBox = styled.div`
  background: var(--surface);
  padding: 22px;
  border-radius: 16px;
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-width: 0;
  @media (max-width: 640px) {
    padding: 16px;
    border-radius: 12px;
  }
`;

export const BoxHeader = styled.div`
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  min-width: 0;
`;

export const BoxTitle = styled.h2`
  margin: 0;
  font-size: 17px;
  font-weight: 650;
  line-height: 1.5;
  color: var(--text);
  overflow-wrap: anywhere;
`;

export const BoxTitleH3 = styled.h3`
  margin: 0;
  font-size: 15px;
  line-height: 1.5;
  font-weight: 650;
  color: var(--text);
  overflow-wrap: anywhere;
`;

export const IconButton = styled.button`
  background: var(--surface);
  border: 1px solid var(--border);
  cursor: pointer;
  padding: 8px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  min-width: 44px;
  min-height: 44px;
  color: var(--muted);
  &:hover {
    color: var(--accent);
    background: var(--surface-soft);
  }
`;

export const ChartCanvas = styled.div<{ $height?: number }>`
  width: 100%;
  min-width: 0;
  height: ${(p) => p.$height ?? 260}px;
  .recharts-text {
    font-family: var(--font-family, sans-serif);
  }
  .recharts-legend-wrapper {
    font-size: 12px;
    line-height: 1.7;
  }
  .recharts-default-legend {
    display: flex;
    justify-content: center;
    flex-wrap: wrap;
    gap: 4px 14px;
  }
`;

export const TableScroll = styled.div`
  width: 100%;
  min-width: 0;
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: 10px;
  table {
    width: 100%;
    min-width: 620px;
    border-collapse: collapse;
    text-align: left;
    font-size: 13px;
    line-height: 1.6;
  }
  th {
    background: var(--surface-soft);
    color: var(--muted);
    font-size: 12px;
    font-weight: 600;
  }
  th,
  td {
    padding: 13px 16px;
    vertical-align: top;
    border-bottom: 1px solid var(--border);
  }
  td {
    color: var(--text);
  }
  tr:last-child td {
    border-bottom: 0;
  }
  td:first-child {
    min-width: 190px;
  }
  td small {
    display: block;
    color: var(--muted);
    font-size: 11px;
    margin-top: 4px;
  }
`;

export const NumericCell = styled.td`
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  font-weight: 600;
`;

export const ScrollableContent = styled.div`
  max-height: 360px;
  overflow-y: auto;
  overscroll-behavior: contain;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
`;

export const QueryInfoText = styled.p`
  margin: 0;
  font-size: 13px;
  line-height: 1.7;
  color: var(--muted);
  overflow-wrap: anywhere;
`;

export const QueryItem = styled.div`
  background: var(--surface-soft);
  border: 1px solid var(--border);
  padding: 14px;
  border-radius: 10px;
  min-width: 0;
  max-width: 100%;
  overflow-wrap: anywhere;
  display: flex;
  flex-direction: column;
  gap: 8px;
`;

export const QueryText = styled.p`
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.7;
  color: var(--text);
  white-space: pre-wrap;
  overflow-wrap: anywhere;
`;

export const ScoreWrapper = styled.div`
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: space-between;
  font-size: 13px;
`;
export const MetricName = styled.span`
  color: var(--muted);
`;
export const ScoreText = styled.span`
  font-variant-numeric: tabular-nums;
  color: var(--accent);
  font-weight: 700;
`;

export const NoDataText = styled.p`
  color: var(--muted);
  text-align: center;
  padding: 30px 14px;
  font-size: 13px;
  line-height: 1.8;
  margin: 0;
`;

export const Disclosure = styled.details`
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  min-width: 0;
  > summary {
    cursor: pointer;
    padding: 18px 20px;
    color: var(--text);
    font-size: 14px;
    font-weight: 600;
    line-height: 1.6;
  }
  > div {
    padding: 0 20px 20px;
    min-width: 0;
  }
  @media (max-width: 640px) {
    > summary {
      padding: 16px;
    }
    > div {
      padding: 0 16px 16px;
    }
  }
`;

export const ModalOverlay = styled.div`
  position: fixed;
  inset: 0;
  background: rgba(17, 17, 17, 0.5);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
  padding: 24px;
  @media (max-width: 640px) {
    padding: 10px;
  }
`;

export const DialogPanel = styled.div`
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--border);
  border-radius: 18px;
  box-shadow: 0 20px 80px rgba(17, 17, 17, 0.2);
  width: min(1120px, 100%);
  max-height: 90dvh;
  overflow-y: auto;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 20px;
  @media (max-width: 640px) {
    padding: 16px;
    border-radius: 12px;
    max-height: 94dvh;
  }
`;

export const ZoomedViewContainer = styled.div`
  display: grid;
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
  gap: 24px;
  min-width: 0;
  @media (max-width: 800px) {
    grid-template-columns: minmax(0, 1fr);
  }
`;
export const ZoomedChartWrapper = styled.div`
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
`;
export const ZoomedQueryWrapper = styled.div`
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
`;
export const BinSelect = styled.select`
  min-height: 44px;
  width: 100%;
  border: 1px solid var(--control-border, #8a8a8a);
  border-radius: 8px;
  padding: 8px 12px;
  color: var(--text);
  background: var(--surface);
  font: inherit;
  font-size: 13px;
`;

export const EmptyActions = styled.div`
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 4px;
`;
