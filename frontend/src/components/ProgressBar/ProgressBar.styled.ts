import styled, { keyframes } from 'styled-components';

const move = keyframes`from { transform: translateX(-110%); } to { transform: translateX(300%); }`;
export const ProgressBarContainer = styled.div`
  display: flex;
  flex-direction: column;
  gap: 14px;
  color: var(--text);
`;
export const ProgressWrapper = styled.div`
  width: 100%;
  height: 8px;
  background: var(--surface-soft);
  border-radius: 8px;
  overflow: hidden;
`;
export const ProgressIndicator = styled.div<{ $progress?: number }>`
  width: ${({ $progress }) => ($progress === undefined ? '35%' : `${$progress}%`)};
  height: 100%;
  background: var(--accent);
  border-radius: inherit;
  transition: width 0.2s ease;
  animation: ${({ $progress }) => ($progress === undefined ? move : 'none')} 1.5s ease-in-out infinite;
  @media (prefers-reduced-motion: reduce) {
    animation: none;
    transition: none;
  }
`;
export const ProgressText = styled.p`
  font-size: 16px;
  font-weight: 600;
`;
export const ProgressMessage = styled.p`
  font-size: 13px;
  color: var(--muted);
`;
