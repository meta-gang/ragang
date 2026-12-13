import styled from 'styled-components';

interface StyledIconButtonProps {
  $width?: string;
  $height?: string;
  $color?: string;
  $backgroundcolor?: string;
  $tintcolor?: string;
  $borderwidth?: string;
  $borderradius?: string;
  $padding?: string;
}
export const StyledIconButton = styled.button<StyledIconButtonProps>`
  display: inline-flex;
  justify-content: center;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  background: ${({ $backgroundcolor }) => $backgroundcolor ?? 'var(--accent)'};
  color: ${({ $color }) => $color ?? '#fff'};
  border-radius: ${({ $borderradius }) => $borderradius ?? '10px'};
  border: ${({ $borderwidth }) => $borderwidth ?? '1px'} solid ${({ $tintcolor }) => $tintcolor ?? 'transparent'};
  padding: ${({ $padding }) => $padding ?? '10px 16px'};
  width: ${({ $width }) => $width ?? 'fit-content'};
  height: ${({ $height }) => $height ?? 'auto'};
  font-family: var(--font-family);
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
  transition: opacity 0.15s ease;
  &:not(:disabled):hover {
    opacity: 0.9;
  }
  &:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
`;
export const Content = styled.span`
  display: inline-flex;
  justify-content: center;
  align-items: center;
  gap: 8px;
  min-width: 0;
`;
export const SvgItem = styled.span`
  display: inline-flex;
  align-items: center;
  flex-shrink: 0;
`;
export const LabelItem = styled.span`
  min-width: 0;
`;
