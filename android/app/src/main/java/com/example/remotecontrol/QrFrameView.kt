package com.example.remotecontrol

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.util.AttributeSet
import android.view.View
import android.view.animation.AccelerateDecelerateInterpolator

/**
 * QR code frame: four corner brackets and a slow scan line in the accent
 * color. The line moves only when the phone lets apps run animations.
 */
class QrFrameView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
) : View(context, attrs) {
    private val density = resources.displayMetrics.density
    private val stroke = 3f * density
    private val inset = stroke / 2f
    private val corner = 32f * density
    private val lineHalf = 1f * density
    private val lineInset = 8f * density

    private val bracketPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = stroke
        strokeCap = Paint.Cap.ROUND
        color = context.getColor(R.color.rc_text)
    }
    private val linePaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        color = context.getColor(R.color.rc_accent)
    }

    private var progress = 0.08f
    private val animator = ValueAnimator.ofFloat(0.08f, 0.92f).apply {
        duration = 2400L
        repeatMode = ValueAnimator.REVERSE
        repeatCount = ValueAnimator.INFINITE
        interpolator = AccelerateDecelerateInterpolator()
        addUpdateListener {
            progress = it.animatedValue as Float
            invalidate()
        }
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (UiMotion.motionOn(context)) animator.start()
    }

    override fun onDetachedFromWindow() {
        animator.cancel()
        super.onDetachedFromWindow()
    }

    override fun onDraw(canvas: Canvas) {
        val w = width.toFloat()
        val h = height.toFloat()
        if (w <= 0f || h <= 0f) return
        val i = inset
        val c = corner
        canvas.drawLines(
            floatArrayOf(
                // top left
                i, i + c, i, i, i, i, i + c, i,
                // top right
                w - i, i + c, w - i, i, w - i, i, w - i - c, i,
                // bottom left
                i, h - i - c, i, h - i, i, h - i, i + c, h - i,
                // bottom right
                w - i, h - i - c, w - i, h - i, w - i, h - i, w - i - c, h - i,
            ),
            bracketPaint,
        )
        if (UiMotion.motionOn(context)) {
            val y = h * progress
            canvas.drawRoundRect(
                lineInset, y - lineHalf, w - lineInset, y + lineHalf,
                lineHalf, lineHalf, linePaint,
            )
        }
    }
}
