import React, { useState, useId, ReactNode } from 'react';
import * as S from './Accordion.styled';
import { ChevronRight } from 'lucide-react';

interface AccordionProps {
  title: ReactNode;
  children: ReactNode;
}

/**
 * A panel whose content is mounted only while it is open.
 *
 * @param props.title Header content; clicking it opens or closes the panel.
 * @param props.children Content shown while the panel is open.
 */
export const Accordion: React.FC<AccordionProps> = ({ title, children }) => {
  const id = useId();
  const [isOpen, setIsOpen] = useState(false);

  const toggleAccordion = () => {
    setIsOpen(!isOpen);
  };

  return (
    <S.AccordionWrapper>
      <S.AccordionHeader
        type="button"
        id={`${id}-trigger`}
        onClick={toggleAccordion}
        aria-expanded={isOpen}
        aria-controls={`${id}-content`}
      >
        {title}
        <ChevronRight size={20} className="icon" />
      </S.AccordionHeader>
      {isOpen && (
        <S.AccordionContent id={`${id}-content`} role="region" aria-labelledby={`${id}-trigger`}>
          {children}
        </S.AccordionContent>
      )}
    </S.AccordionWrapper>
  );
};
