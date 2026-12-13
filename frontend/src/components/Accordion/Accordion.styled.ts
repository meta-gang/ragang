import styled from 'styled-components';

export const AccordionWrapper = styled.div`
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  margin-bottom: 10px;
  overflow: hidden;
`;
export const AccordionHeader = styled.button`
  width: 100%;
  padding: 16px 18px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  background: transparent;
  border: 0;
  border-radius: 0;
  color: var(--text);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  text-align: left;
  &:hover {
    background: var(--surface-soft);
  }
  .icon {
    flex-shrink: 0;
    color: var(--muted);
    transition: transform 0.15s ease;
  }
  &[aria-expanded='true'] .icon {
    transform: rotate(90deg);
  }
  @media (max-width: 640px) {
    padding: 14px;
  }
`;
export const AccordionContent = styled.div`
  padding: 16px 18px;
  border-top: 1px solid var(--border);
  color: var(--text);
  @media (max-width: 640px) {
    padding: 14px;
  }
`;
