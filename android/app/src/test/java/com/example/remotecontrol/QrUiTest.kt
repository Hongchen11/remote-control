package com.example.remotecontrol

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** JVM tests for the QR scan screen helpers. No Android framework. */
class QrUiTest {
    @Test
    fun hintAndWrongCodeAreNotProblems() {
        assertFalse(QrUi.isProblem(QrStatus.HINT))
        assertFalse(QrUi.isProblem(QrStatus.NOT_PAIRING))
    }

    @Test
    fun cameraAndPermissionFailuresAreProblems() {
        assertTrue(QrUi.isProblem(QrStatus.PERMISSION_DENIED))
        assertTrue(QrUi.isProblem(QrStatus.NO_CAMERA))
        assertTrue(QrUi.isProblem(QrStatus.CAMERA_FAILED))
        assertTrue(QrUi.isProblem(QrStatus.PREVIEW_FAILED))
    }

    @Test
    fun scannerKeepsLookingOnHintAndWrongCode() {
        assertTrue(QrUi.keepsScanning(QrStatus.HINT))
        assertTrue(QrUi.keepsScanning(QrStatus.NOT_PAIRING))
        assertFalse(QrUi.keepsScanning(QrStatus.PERMISSION_DENIED))
        assertFalse(QrUi.keepsScanning(QrStatus.NO_CAMERA))
        assertFalse(QrUi.keepsScanning(QrStatus.CAMERA_FAILED))
        assertFalse(QrUi.keepsScanning(QrStatus.PREVIEW_FAILED))
    }

    @Test
    fun problemAndScanningAreOpposites() {
        for (s in QrStatus.values()) {
            assertTrue(QrUi.isProblem(s) != QrUi.keepsScanning(s))
        }
    }
}
