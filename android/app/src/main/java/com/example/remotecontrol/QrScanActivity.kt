package com.example.remotecontrol

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.ImageFormat
import android.hardware.camera2.CameraCaptureSession
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraDevice
import android.hardware.camera2.CameraManager
import android.hardware.camera2.CaptureRequest
import android.media.ImageReader
import android.os.Bundle
import android.os.Handler
import android.os.HandlerThread
import android.util.Size
import android.view.Gravity
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.WindowManager
import android.widget.Button
import android.widget.FrameLayout
import android.widget.TextView

/**
 * Camera scanner for the host QR pairing code. Uses the platform Camera2 API
 * and the pure-Kotlin QrDecoder; no third-party libraries. On success it
 * returns the decoded text in the "payload" intent extra.
 */
class QrScanActivity : Activity(), SurfaceHolder.Callback {
    private lateinit var previewView: SurfaceView
    private lateinit var statusText: TextView
    private var cameraDevice: CameraDevice? = null
    private var captureSession: CameraCaptureSession? = null
    private var imageReader: ImageReader? = null
    private var backgroundThread: HandlerThread? = null
    private var backgroundHandler: Handler? = null
    private var surfaceReady = false
    private var started = false
    private var frameSize = Size(1280, 720)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // The QR code holds the pairing secret. Block screenshots and the
        // recents preview in release builds, like the main screen.
        if ((applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) == 0) {
            window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        }
        previewView = SurfaceView(this).apply { contentDescription = getString(R.string.cd_qr_preview) }
        statusText = TextView(this).apply {
            text = getString(R.string.qr_scan_hint)
            setTextColor(Color.WHITE)
            setBackgroundColor(0xB3000000.toInt())
            textSize = 15f
            setPadding(16, 16, 16, 16)
            gravity = Gravity.CENTER
        }
        val cancel = Button(this).apply {
            text = getString(R.string.action_cancel)
            contentDescription = getString(R.string.cd_qr_cancel)
            setOnClickListener { finish() }
        }
        val root = FrameLayout(this).apply {
            setBackgroundColor(Color.BLACK)
            addView(previewView, FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT,
            ))
            addView(statusText, FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.WRAP_CONTENT,
                Gravity.TOP,
            ))
            addView(cancel, FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT,
                FrameLayout.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL,
            ))
        }
        setContentView(root)
        previewView.holder.addCallback(this)
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.CAMERA), 21)
        }
    }

    override fun onRequestPermissionsResult(
        requestCode: Int,
        permissions: Array<out String>,
        grantResults: IntArray,
    ) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 21) {
            if (grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                maybeStartCamera()
            } else {
                statusText.text = getString(R.string.qr_permission_needed)
                statusText.postDelayed({ finish() }, 2500)
            }
        }
    }

    override fun onResume() {
        super.onResume()
        startBackground()
        maybeStartCamera()
    }

    override fun onPause() {
        super.onPause()
        stopCamera()
        stopBackground()
    }

    private fun startBackground() {
        if (backgroundThread != null) return
        val t = HandlerThread("rc-qr").also { it.start() }
        backgroundThread = t
        backgroundHandler = Handler(t.looper)
    }

    private fun stopBackground() {
        backgroundThread?.quitSafely()
        try {
            backgroundThread?.join(500)
        } catch (_: InterruptedException) {
        }
        backgroundThread = null
        backgroundHandler = null
    }

    override fun surfaceCreated(holder: SurfaceHolder) {
        surfaceReady = true
        maybeStartCamera()
    }

    override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {}

    override fun surfaceDestroyed(holder: SurfaceHolder) {
        surfaceReady = false
    }

    private fun maybeStartCamera() {
        if (started || !surfaceReady) return
        if (!::previewView.isInitialized) return
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) return
        if (previewView.holder.surface?.isValid != true) return
        started = true
        startBackground()
        try {
            openCamera()
        } catch (e: Exception) {
            started = false
            statusText.text = getString(R.string.qr_camera_open_failed, e.message.orEmpty())
        }
    }

    private fun openCamera() {
        val manager = getSystemService(Context.CAMERA_SERVICE) as CameraManager
        var cameraId: String? = null
        for (id in manager.cameraIdList) {
            val ch = manager.getCameraCharacteristics(id)
            if (ch.get(CameraCharacteristics.LENS_FACING) == CameraCharacteristics.LENS_FACING_BACK) {
                cameraId = id
                val map = ch.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP)
                val sizes = map?.getOutputSizes(ImageFormat.YUV_420_888)
                frameSize = chooseSize(sizes) ?: Size(1280, 720)
                break
            }
        }
        if (cameraId == null) {
            statusText.text = getString(R.string.qr_no_back_camera)
            return
        }
        val id = cameraId
        val reader = ImageReader.newInstance(
            frameSize.width, frameSize.height, ImageFormat.YUV_420_888, 2,
        )
        imageReader = reader
        // The listener runs on one HandlerThread, so frames are handled one
        // at a time and need no compare-and-set guard.
        reader.setOnImageAvailableListener({ r ->
            val image = r.acquireLatestImage() ?: return@setOnImageAvailableListener
            try {
                val luma = lumaFrom(image)
                val text = QrDecoder.decodeLuma(luma, image.width, image.height)
                if (text != null) {
                    val pairing = parseQrPairing(text)
                    if (pairing != null) {
                        runOnUiThread { finishWith(pairing) }
                    } else {
                        runOnUiThread {
                            if (!isFinishing) statusText.text = getString(R.string.qr_not_pairing)
                        }
                    }
                }
            } finally {
                image.close()
            }
        }, backgroundHandler)
        manager.openCamera(id, object : CameraDevice.StateCallback() {
            override fun onOpened(camera: CameraDevice) {
                cameraDevice = camera
                try {
                    createSession(camera)
                } catch (e: Exception) {
                    runOnUiThread { statusText.text = getString(R.string.qr_session_failed, e.message.orEmpty()) }
                }
            }

            override fun onDisconnected(camera: CameraDevice) {
                camera.close()
                cameraDevice = null
            }

            override fun onError(camera: CameraDevice, error: Int) {
                camera.close()
                cameraDevice = null
                runOnUiThread { statusText.text = getString(R.string.qr_camera_error, error) }
            }
        }, backgroundHandler)
    }

    private fun chooseSize(sizes: Array<out Size>?): Size? {
        if (sizes == null) return null
        val usable = sizes.filter { it.width <= 1280 && it.height <= 720 && it.width >= 320 }
        return (usable.maxByOrNull { it.width * it.height } ?: sizes.minByOrNull { it.width * it.height })
    }

    private fun createSession(camera: CameraDevice) {
        val reader = imageReader ?: return
        val previewSurface = previewView.holder.surface
        val targets = listOf<Surface>(previewSurface, reader.surface)
        @Suppress("DEPRECATION")
        camera.createCaptureSession(targets, object : CameraCaptureSession.StateCallback() {
            override fun onConfigured(session: CameraCaptureSession) {
                captureSession = session
                try {
                    val request = camera.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW)
                    request.addTarget(previewSurface)
                    request.addTarget(reader.surface)
                    request.set(CaptureRequest.CONTROL_AF_MODE, CaptureRequest.CONTROL_AF_MODE_CONTINUOUS_PICTURE)
                    session.setRepeatingRequest(request.build(), null, backgroundHandler)
                } catch (e: Exception) {
                    runOnUiThread { statusText.text = getString(R.string.qr_preview_failed, e.message.orEmpty()) }
                }
            }

            override fun onConfigureFailed(session: CameraCaptureSession) {
                runOnUiThread { statusText.text = getString(R.string.qr_preview_start_failed) }
            }
        }, backgroundHandler)
    }

    /** Copy the Y (luminance) plane into a compact byte array. */
    private fun lumaFrom(image: android.media.Image): ByteArray {
        val w = image.width
        val h = image.height
        val plane = image.planes[0]
        val buffer = plane.buffer
        val rowStride = plane.rowStride
        val pixelStride = plane.pixelStride
        val out = ByteArray(w * h)
        if (pixelStride == 1) {
            for (row in 0 until h) {
                val base = row * rowStride
                if (base + w <= buffer.limit()) {
                    buffer.position(base)
                    buffer.get(out, row * w, w)
                }
            }
        } else {
            for (row in 0 until h) {
                val base = row * rowStride
                for (col in 0 until w) {
                    val idx = base + col * pixelStride
                    if (idx < buffer.limit()) out[row * w + col] = buffer.get(idx)
                }
            }
        }
        return out
    }

    private fun finishWith(pairing: QrPairing) {
        if (isFinishing) return
        setResult(RESULT_OK, Intent()
            .putExtra("code", pairing.code)
            .putExtra("host_id", pairing.hostId)
            .putExtra("host", pairing.host)
            .putExtra("port", pairing.port)
            .putExtra("helper_port", pairing.helperPort)
            .putExtra("mac", pairing.mac))
        finish()
    }

    private fun stopCamera() {
        try {
            captureSession?.close()
        } catch (_: Exception) {
        }
        captureSession = null
        try {
            cameraDevice?.close()
        } catch (_: Exception) {
        }
        cameraDevice = null
        try {
            imageReader?.close()
        } catch (_: Exception) {
        }
        imageReader = null
        started = false
    }
}
