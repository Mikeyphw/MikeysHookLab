package com.mikeyphw.hooklab.ui;

import androidx.lifecycle.ViewModel;

/** Retains only bounded, version-checked positive icon states across recreation. */
public final class CatalogIconState extends ViewModel {
    final AppIconProvider.Retained icons=new AppIconProvider.Retained();
    @Override protected void onCleared(){icons.cache.clear();}
}
