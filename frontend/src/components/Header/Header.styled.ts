import styled from 'styled-components';
import { NavLink } from 'react-router-dom';

export const AppShell = styled.div`
  min-height: 100vh;
  display: grid;
  grid-template-columns: 208px minmax(0, 1fr);

  @media (max-width: 960px) {
    grid-template-columns: minmax(0, 1fr);
  }
`;

export const MainContent = styled.main`
  min-width: 0;
  width: 100%;
  max-width: 1500px;
  margin: 0 auto;
  padding: 30px 32px 48px;
  &:focus {
    outline: none;
  }

  @media (max-width: 1200px) {
    padding: 26px 24px 40px;
  }
  @media (max-width: 640px) {
    padding: 22px 16px 32px;
    scroll-margin-top: 130px;
  }
`;

export const SkipLink = styled.a`
  position: fixed;
  left: 18px;
  top: -80px;
  z-index: 2000;
  padding: 12px 18px;
  border-radius: 10px;
  background: var(--accent);
  color: #fff;
  font-weight: 600;
  text-decoration: none;
  &:focus {
    top: 12px;
  }
`;

export const HeaderContainer = styled.header`
  position: sticky;
  top: 0;
  align-self: start;
  height: 100vh;
  height: 100dvh;
  display: flex;
  flex-direction: column;
  padding: 32px 16px 24px;
  background: var(--surface);
  border-right: 1px solid var(--border);

  @media (max-width: 960px) {
    z-index: 40;
    height: auto;
    display: grid;
    grid-template-columns: 1fr auto;
    align-items: center;
    gap: 16px;
    padding: 14px 24px;
    border-right: 0;
    border-bottom: 1px solid var(--border);
  }
  @media (max-width: 640px) {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
    padding: 14px 16px 10px;
  }
`;

export const TitleWrapper = styled(NavLink)`
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 8px;
  color: var(--text);
  text-decoration: none;
  width: fit-content;
  min-width: 0;
  @media (max-width: 960px) {
    padding: 0;
  }
`;
export const BrandMark = styled.span`
  display: grid;
  place-items: center;
  flex: 0 0 38px;
  width: 38px;
  height: 38px;
  border-radius: 11px;
  background: var(--accent);
  color: #fff;
  @media (max-width: 640px) {
    width: 32px;
    height: 32px;
    flex-basis: 32px;
    border-radius: 9px;
  }
`;
export const BrandCopy = styled.span`
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
`;
export const Title = styled.span`
  font-size: 18px;
  line-height: 1.2;
  font-weight: 700;
  letter-spacing: -0.025em;
`;
export const Subtitle = styled.span`
  font-size: 11px;
  line-height: 1.4;
  color: var(--muted);
  @media (max-width: 960px) {
    display: none;
  }
`;
export const NavLabel = styled.p`
  margin: 42px 12px 12px;
  color: var(--muted);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  @media (max-width: 960px) {
    display: none;
  }
`;
export const Nav = styled.nav`
  display: flex;
  flex-direction: column;
  gap: 6px;
  @media (max-width: 960px) {
    flex-direction: row;
    gap: 4px;
  }
  @media (max-width: 640px) {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
`;
export const NavItem = styled(NavLink)`
  display: flex;
  align-items: center;
  gap: 11px;
  min-height: 44px;
  padding: 11px 14px;
  border-radius: 10px;
  color: var(--muted);
  font-size: 14px;
  font-weight: 500;
  text-decoration: none;
  white-space: nowrap;
  transition:
    color 0.15s ease,
    background 0.15s ease;
  svg {
    flex-shrink: 0;
  }
  &:hover {
    color: var(--text);
    background: var(--surface-soft);
  }
  &.active {
    color: var(--accent);
    background: var(--accent-soft);
    font-weight: 600;
  }
  @media (max-width: 960px) {
    padding: 10px 13px;
  }
  @media (max-width: 640px) {
    justify-content: center;
    gap: 7px;
    padding: 9px 6px;
    font-size: 13px;
  }
  @media (max-width: 380px) {
    gap: 5px;
    padding: 9px 4px;
    font-size: 12px;
    svg {
      width: 16px;
      height: 16px;
    }
  }
`;
export const Footer = styled.div`
  margin-top: auto;
  padding: 24px 12px 0;
  color: var(--muted);
  border-top: 1px solid var(--border);
  font-size: 11px;
  line-height: 1.65;
  strong {
    display: block;
    margin-bottom: 3px;
    color: var(--text);
    font-weight: 600;
  }
  a {
    display: inline-block;
    margin-top: 12px;
    color: var(--muted);
    text-underline-offset: 3px;
  }
  @media (max-width: 960px) {
    display: none;
  }
`;

export const LanguageControl = styled.div`
  padding: 12px 8px;
  label {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 7px;
    font-size: 13px;
  }
  select {
    border: 1px solid var(--border);
    padding: 5px 7px;
    border-radius: 6px;
    color: var(--text);
    background: var(--surface);
  }
  @media (max-width: 960px) {
    padding: 0;
  }
`;
