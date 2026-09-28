"use client";

import { motion } from "framer-motion";

interface GlobalContourPatternProps {
  className?: string;
}

export function GlobalContourPattern({
  className = "",
}: GlobalContourPatternProps) {
  return (
    <div
      className={`absolute inset-0 overflow-hidden pointer-events-none z-0 ${className}`}
      aria-hidden="true"
    >
      <motion.div
        className="absolute inset-[-12%] opacity-[0.14] mix-blend-screen"
        animate={{
          x: [0, 24, 0],
          y: [0, -18, 0],
        }}
        transition={{
          duration: 36,
          repeat: Infinity,
          ease: "easeInOut",
        }}
      >
        <svg
          className="w-full h-full"
          viewBox="0 0 1600 1400"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          preserveAspectRatio="xMidYMid slice"
        >
          <defs>
            <linearGradient
              id="contour-line-primary"
              x1="0"
              y1="0"
              x2="1600"
              y2="1400"
              gradientUnits="userSpaceOnUse"
            >
              <stop offset="0%" stopColor="rgba(59,130,246,0.28)" />
              <stop offset="50%" stopColor="rgba(255,255,255,0.12)" />
              <stop offset="100%" stopColor="rgba(34,211,238,0.22)" />
            </linearGradient>

            <linearGradient
              id="contour-line-secondary"
              x1="1600"
              y1="0"
              x2="0"
              y2="1400"
              gradientUnits="userSpaceOnUse"
            >
              <stop offset="0%" stopColor="rgba(255,255,255,0.08)" />
              <stop offset="50%" stopColor="rgba(59,130,246,0.18)" />
              <stop offset="100%" stopColor="rgba(34,211,238,0.14)" />
            </linearGradient>

            <filter id="contour-soft-blur" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="0.35" />
            </filter>
          </defs>

          <g filter="url(#contour-soft-blur)">
            <path
              d="M-120 210C90 130 214 152 342 233C470 314 586 354 726 309C866 264 965 174 1094 172C1223 170 1328 246 1455 289C1582 332 1704 309 1788 258"
              stroke="url(#contour-line-primary)"
              strokeWidth="1"
            />
            <path
              d="M-160 330C37 282 178 298 302 370C426 442 532 496 676 468C820 440 928 338 1059 327C1190 316 1299 380 1426 423C1553 466 1668 450 1776 398"
              stroke="url(#contour-line-secondary)"
              strokeWidth="1"
            />
            <path
              d="M-130 470C48 438 201 458 330 526C459 594 575 650 721 634C867 618 965 530 1089 516C1213 502 1324 554 1458 595C1592 636 1708 624 1808 577"
              stroke="url(#contour-line-primary)"
              strokeWidth="1"
            />
            <path
              d="M-110 620C84 573 219 586 348 655C477 724 585 788 726 773C867 758 971 670 1101 660C1231 650 1339 708 1467 748C1595 788 1715 773 1816 720"
              stroke="url(#contour-line-secondary)"
              strokeWidth="1"
            />
            <path
              d="M-150 770C54 714 191 729 321 801C451 873 566 931 712 920C858 909 968 812 1098 801C1228 790 1340 851 1467 889C1594 927 1706 907 1820 851"
              stroke="url(#contour-line-primary)"
              strokeWidth="1"
            />
            <path
              d="M-100 930C110 890 233 900 365 966C497 1032 612 1084 751 1064C890 1044 987 952 1110 942C1233 932 1339 988 1462 1025C1585 1062 1712 1049 1828 994"
              stroke="url(#contour-line-secondary)"
              strokeWidth="1"
            />
            <path
              d="M-130 1090C76 1033 209 1047 338 1118C467 1189 584 1243 730 1227C876 1211 980 1120 1108 1109C1236 1098 1347 1158 1475 1198C1603 1238 1719 1222 1826 1170"
              stroke="url(#contour-line-primary)"
              strokeWidth="1"
            />

            <path
              d="M184 64C145 122 126 178 133 250C140 322 184 388 179 468C174 548 121 627 126 719C131 811 201 890 211 980C221 1070 183 1151 133 1237"
              stroke="url(#contour-line-secondary)"
              strokeWidth="0.9"
            />
            <path
              d="M462 20C426 94 414 165 424 249C434 333 484 406 480 487C476 568 420 648 426 741C432 834 501 909 513 997C525 1085 495 1160 448 1260"
              stroke="url(#contour-line-primary)"
              strokeWidth="0.9"
            />
            <path
              d="M768 -12C733 64 723 141 736 226C749 311 800 386 796 472C792 558 736 639 742 732C748 825 815 897 827 987C839 1077 815 1157 780 1272"
              stroke="url(#contour-line-secondary)"
              strokeWidth="0.9"
            />
            <path
              d="M1088 6C1051 81 1037 158 1048 245C1059 332 1112 410 1108 496C1104 582 1046 659 1051 749C1056 839 1125 913 1138 1004C1151 1095 1129 1175 1091 1284"
              stroke="url(#contour-line-primary)"
              strokeWidth="0.9"
            />
            <path
              d="M1398 30C1360 98 1343 172 1350 257C1357 342 1404 416 1400 500C1396 584 1349 662 1354 753C1359 844 1421 919 1431 1013C1441 1107 1410 1194 1360 1288"
              stroke="url(#contour-line-secondary)"
              strokeWidth="0.9"
            />
          </g>
        </svg>
      </motion.div>

      <motion.div
        className="absolute inset-[-10%] opacity-[0.08] mix-blend-screen"
        animate={{
          x: [0, -18, 0],
          y: [0, 14, 0],
        }}
        transition={{
          duration: 48,
          repeat: Infinity,
          ease: "easeInOut",
        }}
      >
        <svg
          className="w-full h-full"
          viewBox="0 0 1600 1400"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          preserveAspectRatio="xMidYMid slice"
        >
          <defs>
            <radialGradient
              id="contour-rings"
              cx="0"
              cy="0"
              r="1"
              gradientUnits="userSpaceOnUse"
              gradientTransform="translate(800 700) rotate(90) scale(640 860)"
            >
              <stop offset="0%" stopColor="rgba(255,255,255,0.16)" />
              <stop offset="45%" stopColor="rgba(59,130,246,0.10)" />
              <stop offset="100%" stopColor="rgba(34,211,238,0.02)" />
            </radialGradient>
          </defs>

          <ellipse cx="800" cy="700" rx="300" ry="180" stroke="url(#contour-rings)" strokeWidth="1" />
          <ellipse cx="800" cy="700" rx="430" ry="255" stroke="url(#contour-rings)" strokeWidth="1" />
          <ellipse cx="800" cy="700" rx="570" ry="340" stroke="url(#contour-rings)" strokeWidth="1" />
          <ellipse cx="800" cy="700" rx="730" ry="430" stroke="url(#contour-rings)" strokeWidth="1" />
        </svg>
      </motion.div>
    </div>
  );
}