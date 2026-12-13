import React from 'react';
import { Content, LabelItem, StyledIconButton, SvgItem } from './Button.styled';

interface IconButtonProps {
  label: string;
  svg?: React.ReactElement;
  width?: string;
  height?: string;
  color?: string;
  backgroundColor?: string;
  tintColor?: string;
  borderWidth?: string;
  borderRadius?: string;
  padding?: string;
  disabled?: boolean;
  type?: 'button' | 'submit' | 'reset';
  onClick: (e?: React.MouseEvent<HTMLButtonElement>) => void;
}

export const IconButton = ({
  label,
  width,
  height,
  color,
  backgroundColor,
  tintColor,
  borderWidth,
  borderRadius,
  padding,
  svg,
  disabled,
  type = 'button',
  onClick,
}: IconButtonProps) => (
  <StyledIconButton
    $width={width}
    $height={height}
    $color={color}
    $backgroundcolor={backgroundColor}
    $tintcolor={tintColor}
    $borderwidth={borderWidth}
    $borderradius={borderRadius}
    $padding={padding}
    disabled={disabled}
    type={type}
    onClick={onClick}
  >
    <Content>
      {svg && <SvgItem aria-hidden="true">{svg}</SvgItem>}
      <LabelItem>{label}</LabelItem>
    </Content>
  </StyledIconButton>
);
