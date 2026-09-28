import { ImageResponse } from 'next/og';

export const runtime = 'edge';

// Стандартный размер для иконки Apple-устройств
export const size = {
  width: 180,
  height: 180,
};
export const contentType = 'image/png';

export default function AppleIcon() {
  return new ImageResponse(
    (
      <div
        style={{
          width: '100%',
          height: '100%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          background: '#030712',
        }}
      >
        <svg
          viewBox="12 12 76 78"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          style={{ width: '85%', height: '85%' }}
        >
          {/* Кольцо логотипа (синее) */}
          <path
            d="M50 15C30.67 15 15 30.67 15 50C15 69.33 30.67 85 50 85C57.43 85 64.33 82.68 70 78.76L80 88L85 83L75.64 73.44C81.4 67.09 85 58.96 85 50C85 30.67 69.33 15 50 15ZM50 75C36.19 75 25 63.81 25 50C25 36.19 36.19 25 50 25C63.81 25 75 36.19 75 50C75 63.81 63.81 75 50 75Z"
            fill="#3b82f6"
          />
          {/* Внутренняя буква B (голубая) */}
          <path
            d="M40 35H55C62 35 65 38 65 42.5C65 46 63 48.5 58 49.5C64 50.5 67 53 67 57.5C67 62 62 65 55 65H40V35ZM48 46H53C56 46 57 44.5 57 42.5C57 40.5 56 39 53 39H48V46ZM48 61H54C57 61 59 59.5 59 57.5C59 55.5 57 54 54 54H48V61Z"
            fill="#93c5fd"
          />
        </svg>
      </div>
    ),
    {
      ...size,
    }
  );
}