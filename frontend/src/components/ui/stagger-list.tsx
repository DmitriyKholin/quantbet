"use client";

import { motion } from "framer-motion";
import { ReactNode } from "react";

export function StaggerList({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <motion.div
      initial="hidden"
      whileInView="visible"
      viewport={{ once: true, margin: "-10%" }}
      variants={{
        hidden: {},
        visible: {
          transition: {
            staggerChildren: 0.15,
          },
        },
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function StaggerItem({
  children,
  className = "",
  variant = "content"
}: {
  children: ReactNode;
  className?: string;
  variant?: "content" | "hero";
}) {
  return (
    <motion.div
      variants={{
        hidden: {
          opacity: 0,
          y: variant === "hero" ? 40 : 20,
          scale: variant === "hero" ? 0.95 : 1,
          filter: "blur(10px)"
        },
        visible: {
          opacity: 1,
          y: 0,
          scale: 1,
          filter: "blur(0px)",
          transition: {
            duration: variant === "hero" ? 0.8 : 0.6,
            ease: [0.21, 0.47, 0.32, 0.98]
          }
        },
      }}
      className={className}
    >
      {children}
    </motion.div>
  );
}