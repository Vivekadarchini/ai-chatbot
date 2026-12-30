import React from 'react';

export default function BrandLogo({ size = 'md' }) {
  const dim =
    size === 'sm'
      ? 'h-8 w-8 rounded-[10px]'
      : size === 'lg'
      ? 'h-12 w-12 rounded-[16px]'
      : 'h-9 w-9 rounded-[12px]';
  const iconSize = size === 'sm' ? 16 : size === 'lg' ? 24 : 19;

  return (
    <div
      className={`flex shrink-0 items-center justify-center bg-primary-light text-primary border border-primary/15 ${dim}`}
      aria-hidden="true"
    >
      <svg
        width={iconSize}
        height={iconSize}
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <path
          d="M4 6.5C4 5.67 4.67 5 5.5 5H10.5C11.33 5 12 5.67 12 6.5V19C12 18.17 11.33 17.5 10.5 17.5H5.5C4.67 17.5 4 16.83 4 16V6.5Z"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
        <path
          d="M20 6.5C20 5.67 19.33 5 18.5 5H13.5C12.67 5 12 5.67 12 6.5V19C12 18.17 12.67 17.5 13.5 17.5H18.5C19.33 17.5 20 16.83 20 16V6.5Z"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
}
