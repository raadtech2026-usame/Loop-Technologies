import type { ImgHTMLAttributes } from 'react';

type BrandLogoProps = Omit<ImgHTMLAttributes<HTMLImageElement>, 'src' | 'alt'> & {
  size?: 'sm' | 'md' | 'lg';
};

const sizes = {
  sm: 'h-11 w-11 rounded-xl',
  md: 'h-14 w-14 rounded-2xl',
  lg: 'h-20 w-20 rounded-[1.35rem]',
};

export function BrandLogo({ size = 'md', className = '', ...props }: BrandLogoProps) {
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center overflow-hidden bg-white shadow-sm ring-1 ring-slate-900/5 ${sizes[size]} ${className}`}
    >
      <img
        src="/logoloop.jpg"
        alt="Loop Technologies"
        className="h-full w-full object-contain"
        {...props}
      />
    </span>
  );
}
