package com.dimnih.furycubeg11

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import org.junit.Rule
import org.junit.Test

class HubUiTest {
    @get:Rule
    val rule = createAndroidComposeRule<MainActivity>()

    @Test
    fun canNavigateAllResponsiveTabsAndSubPages() {
        rule.onNodeWithText("FURYCUBE G11").assertIsDisplayed()
        rule.onNodeWithText("Connect Your Mouse").assertIsDisplayed()

        rule.onNodeWithText("Buttons").performClick()
        rule.onNodeWithText("Tap a Button to Customize").assertIsDisplayed()

        rule.onNodeWithText("Tune").performClick()
        rule.onNodeWithText("RGB & Power").performClick()
        rule.onNodeWithText("Power Saving").performScrollTo().assertIsDisplayed()

        rule.onNodeWithText("More").performClick()
        rule.onNodeWithText("Profiles & Reset").performClick()
        rule.onNodeWithText("Factory Reset Mouse").assertIsDisplayed()

        rule.onNodeWithText("Home").performClick()
        rule.onNodeWithText("Connect Your Mouse").assertIsDisplayed()
    }
}
